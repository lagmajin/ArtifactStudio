#include <Jolt/Jolt.h>
#include <Jolt/RegisterTypes.h>
#include <Jolt/Core/Factory.h>
#include <Jolt/Core/JobSystemThreadPool.h>
#include <Jolt/Core/Memory.h>
#include <Jolt/Core/TempAllocator.h>
#include <Jolt/Physics/Body/BodyCreationSettings.h>
#include <Jolt/Physics/Collision/Shape/BoxShape.h>
#include <Jolt/Physics/Collision/Shape/ConvexHullShape.h>
#include <Jolt/Physics/Collision/Shape/ConvexShape.h>
#include <Jolt/Physics/Collision/Shape/SphereShape.h>
#include <Jolt/Physics/Collision/ContactListener.h>
#include <Jolt/Physics/PhysicsSystem.h>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

#include "Fracture3DGenerator.hpp"

namespace {

struct AllocationHeader {
  void* base;
  std::size_t size;
};

std::atomic_size_t liveJoltBytes = 0;
std::atomic_size_t peakJoltBytes = 0;
std::atomic_uint64_t joltAllocationCount = 0;
std::atomic_uint64_t joltReallocationCount = 0;
std::atomic_uint64_t joltFreeCount = 0;
std::atomic_uint64_t joltAllocatedBytes = 0;

void recordPeak(std::size_t liveBytes) {
  std::size_t peak = peakJoltBytes.load(std::memory_order_relaxed);
  while (peak < liveBytes &&
         !peakJoltBytes.compare_exchange_weak(
             peak, liveBytes, std::memory_order_relaxed)) {
  }
}

void* trackedAllocateAligned(std::size_t size, std::size_t alignment) {
  if (size == 0) {
    return nullptr;
  }
  alignment = std::max(alignment, alignof(std::max_align_t));
  if ((alignment & (alignment - 1)) != 0 ||
      size > std::numeric_limits<std::size_t>::max() -
                 sizeof(AllocationHeader) - (alignment - 1)) {
    return nullptr;
  }
  const std::size_t allocationSize =
      size + sizeof(AllocationHeader) + (alignment - 1);
  void* base = std::malloc(allocationSize);
  if (base == nullptr) {
    return nullptr;
  }
  const auto firstAddress = reinterpret_cast<std::uintptr_t>(base) +
                            sizeof(AllocationHeader);
  const auto alignedAddress =
      (firstAddress + alignment - 1) & ~(static_cast<std::uintptr_t>(alignment) - 1);
  auto* header = reinterpret_cast<AllocationHeader*>(
      alignedAddress - sizeof(AllocationHeader));
  header->base = base;
  header->size = size;
  const std::size_t live =
      liveJoltBytes.fetch_add(size, std::memory_order_relaxed) + size;
  joltAllocationCount.fetch_add(1, std::memory_order_relaxed);
  joltAllocatedBytes.fetch_add(size, std::memory_order_relaxed);
  recordPeak(live);
  return reinterpret_cast<void*>(alignedAddress);
}

void* trackedAllocate(std::size_t size) {
  return trackedAllocateAligned(size, alignof(std::max_align_t));
}

void* trackedReallocate(void* block, std::size_t oldSize,
                        std::size_t newSize) {
  if (block == nullptr) {
    return trackedAllocate(newSize);
  }
  if (newSize == 0) {
    auto* header = reinterpret_cast<AllocationHeader*>(block) - 1;
    liveJoltBytes.fetch_sub(header->size, std::memory_order_relaxed);
    std::free(header->base);
    joltFreeCount.fetch_add(1, std::memory_order_relaxed);
    return nullptr;
  }
  auto* oldHeader = reinterpret_cast<AllocationHeader*>(block) - 1;
  void* replacement = trackedAllocate(newSize);
  if (replacement == nullptr) {
    return nullptr;
  }
  std::memcpy(replacement, block, std::min({oldHeader->size, oldSize, newSize}));
  liveJoltBytes.fetch_sub(oldHeader->size, std::memory_order_relaxed);
  std::free(oldHeader->base);
  joltFreeCount.fetch_add(1, std::memory_order_relaxed);
  joltReallocationCount.fetch_add(1, std::memory_order_relaxed);
  return replacement;
}

void trackedFree(void* block) {
  if (block == nullptr) {
    return;
  }
  auto* header = reinterpret_cast<AllocationHeader*>(block) - 1;
  liveJoltBytes.fetch_sub(header->size, std::memory_order_relaxed);
  std::free(header->base);
  joltFreeCount.fetch_add(1, std::memory_order_relaxed);
}

void* trackedAlignedAllocate(std::size_t size, std::size_t alignment) {
  return trackedAllocateAligned(size, alignment);
}

void trackedAlignedFree(void* block) { trackedFree(block); }

void resetPeakToCurrent() {
  peakJoltBytes.store(liveJoltBytes.load(std::memory_order_relaxed),
                      std::memory_order_relaxed);
}

namespace Layers {
constexpr JPH::ObjectLayer Static = 0;
constexpr JPH::ObjectLayer Moving = 1;
constexpr JPH::ObjectLayer Filtered = 2;
constexpr JPH::ObjectLayer Sensor = 3;
constexpr JPH::uint Count = 4;
}

namespace BroadPhaseLayers {
const JPH::BroadPhaseLayer Static{0};
const JPH::BroadPhaseLayer Moving{1};
constexpr JPH::uint Count = 2;
}

class BroadPhaseLayerMap final : public JPH::BroadPhaseLayerInterface {
public:
  JPH::uint GetNumBroadPhaseLayers() const override {
    return BroadPhaseLayers::Count;
  }

  JPH::BroadPhaseLayer GetBroadPhaseLayer(
      JPH::ObjectLayer objectLayer) const override {
    return objectLayer == Layers::Static ? BroadPhaseLayers::Static
                                         : BroadPhaseLayers::Moving;
  }

  const char* GetBroadPhaseLayerName(
      JPH::BroadPhaseLayer broadPhaseLayer) const override {
    return broadPhaseLayer == BroadPhaseLayers::Static ? "Static" : "Moving";
  }
};

class ObjectVsBroadPhaseFilter final
    : public JPH::ObjectVsBroadPhaseLayerFilter {
public:
  bool ShouldCollide(JPH::ObjectLayer objectLayer,
                     JPH::BroadPhaseLayer broadPhaseLayer) const override {
    return objectLayer != Layers::Static ||
           broadPhaseLayer == BroadPhaseLayers::Moving;
  }
};

class ObjectPairFilter final : public JPH::ObjectLayerPairFilter {
public:
  explicit ObjectPairFilter(bool allowFilteredPair)
      : allowFilteredPair_(allowFilteredPair) {}

  bool ShouldCollide(JPH::ObjectLayer first,
                     JPH::ObjectLayer second) const override {
    if (first == Layers::Static || second == Layers::Static) {
      return first != Layers::Static || second != Layers::Static;
    }
    if (first == Layers::Sensor || second == Layers::Sensor) {
      return first != Layers::Sensor || second != Layers::Sensor;
    }
    if ((first == Layers::Moving && second == Layers::Filtered) ||
        (first == Layers::Filtered && second == Layers::Moving)) {
      return allowFilteredPair_;
    }
    return first == Layers::Moving || second == Layers::Moving;
  }

private:
  bool allowFilteredPair_ = false;
};

class ContactCounter final : public JPH::ContactListener {
public:
  void OnContactAdded(const JPH::Body& first, const JPH::Body& second,
                      const JPH::ContactManifold&,
                      JPH::ContactSettings&) override {
    contactAdded_.fetch_add(1, std::memory_order_relaxed);
    if (first.IsSensor() || second.IsSensor()) {
      sensorContactAdded_.fetch_add(1, std::memory_order_relaxed);
    }
  }

  void OnContactPersisted(const JPH::Body& first, const JPH::Body& second,
                          const JPH::ContactManifold&,
                          JPH::ContactSettings&) override {
    contactPersisted_.fetch_add(1, std::memory_order_relaxed);
    if (first.IsSensor() || second.IsSensor()) {
      sensorContactPersisted_.fetch_add(1, std::memory_order_relaxed);
    }
  }

  void OnContactRemoved(const JPH::SubShapeIDPair&) override {
    contactRemoved_.fetch_add(1, std::memory_order_relaxed);
  }

  std::uint64_t contactAdded() const { return contactAdded_.load(); }
  std::uint64_t contactPersisted() const { return contactPersisted_.load(); }
  std::uint64_t sensorContactAdded() const {
    return sensorContactAdded_.load();
  }
  std::uint64_t sensorContactPersisted() const {
    return sensorContactPersisted_.load();
  }
  std::uint64_t contactRemoved() const { return contactRemoved_.load(); }

private:
  std::atomic_uint64_t contactAdded_{0};
  std::atomic_uint64_t contactPersisted_{0};
  std::atomic_uint64_t sensorContactAdded_{0};
  std::atomic_uint64_t sensorContactPersisted_{0};
  std::atomic_uint64_t contactRemoved_{0};
};

struct Options {
  std::string scenario = "drop";
  int hz = 60;
  int collisionSteps = 1;
  int velocitySteps = 10;
  int positionSteps = 2;
  int bodyCount = 12;
  int steps = 240;
  int recreateCount = 1;
  float friction = 0.7f;
  float restitution = 0.0f;
  float density = 1000.0f;
  float linearDamping = 0.0f;
  float angularDamping = 0.0f;
  float gravityFactor = 1.0f;
  bool ccd = false;
  bool expectTunnel = false;
  bool filterPair = false;
  std::uint64_t fractureSeed = 1;
  int fragmentCount = 27;
  float burstSpeed = 0.0f;
  std::filesystem::path output;
};

struct Sample {
  JPH::BodyID id;
  const char* shape = "box";
  float radius = 0.5f;
  const char* motionType = "dynamic";
};

int parseInt(std::string_view value, const char* name) {
  try {
    std::size_t consumed = 0;
    const int result = std::stoi(std::string(value), &consumed);
    if (consumed != value.size()) {
      throw std::invalid_argument("trailing characters");
    }
    return result;
  } catch (const std::exception&) {
    throw std::runtime_error(std::string("invalid ") + name + ": " +
                             std::string(value));
  }
}

float parseFloat(std::string_view value, const char* name) {
  try {
    std::size_t consumed = 0;
    const float result = std::stof(std::string(value), &consumed);
    if (consumed != value.size() || !std::isfinite(result)) {
      throw std::invalid_argument("invalid float");
    }
    return result;
  } catch (const std::exception&) {
    throw std::runtime_error(std::string("invalid ") + name + ": " +
                             std::string(value));
  }
}

std::uint64_t parseUInt64(std::string_view value, const char* name) {
  try {
    std::size_t consumed = 0;
    const unsigned long long result = std::stoull(std::string(value), &consumed);
    if (consumed != value.size()) {
      throw std::invalid_argument("trailing characters");
    }
    return static_cast<std::uint64_t>(result);
  } catch (const std::exception&) {
    throw std::runtime_error(std::string("invalid ") + name + ": " +
                             std::string(value));
  }
}

Options parseOptions(int argc, char** argv) {
  Options options;
  for (int index = 1; index < argc; ++index) {
    const std::string_view key(argv[index]);
    if (key == "--help") {
      std::cout << "Physics3DLabRunner --scenario freefall|drop|stack|ccd|stress|body_modes|material_slide|material_bounce|collision_filter|sensor_trigger|fracture_drop|fracture_burst "
                   "--hz N --collision-steps N --velocity-steps N "
                   "--position-steps N --bodies N --steps N "
                   "--friction 0..1 --restitution 0..1 "
                   "--density 0.01..100000 --linear-damping 0..10 "
                   "--angular-damping 0..10 --gravity-factor 0..10 --ccd on|off "
                   "--expect-tunnel on|off "
                   "--filter-pair on|off "
                   "--fracture-seed N --fragments 1..256 --burst-speed 0..20 "
                   "--recreate-count N "
                   "--output path.csv\n";
      std::exit(0);
    }
    if (index + 1 >= argc) {
      throw std::runtime_error("missing value after " + std::string(key));
    }
    const std::string_view value(argv[++index]);
    if (key == "--scenario") {
      options.scenario = value;
    } else if (key == "--hz") {
      options.hz = parseInt(value, "hz");
    } else if (key == "--collision-steps") {
      options.collisionSteps = parseInt(value, "collision steps");
    } else if (key == "--velocity-steps") {
      options.velocitySteps = parseInt(value, "velocity steps");
    } else if (key == "--position-steps") {
      options.positionSteps = parseInt(value, "position steps");
    } else if (key == "--bodies") {
      options.bodyCount = parseInt(value, "body count");
    } else if (key == "--steps") {
      options.steps = parseInt(value, "steps");
    } else if (key == "--recreate-count") {
      options.recreateCount = parseInt(value, "recreate count");
    } else if (key == "--friction") {
      options.friction = parseFloat(value, "friction");
    } else if (key == "--restitution") {
      options.restitution = parseFloat(value, "restitution");
    } else if (key == "--density") {
      options.density = parseFloat(value, "density");
    } else if (key == "--linear-damping") {
      options.linearDamping = parseFloat(value, "linear damping");
    } else if (key == "--angular-damping") {
      options.angularDamping = parseFloat(value, "angular damping");
    } else if (key == "--gravity-factor") {
      options.gravityFactor = parseFloat(value, "gravity factor");
    } else if (key == "--ccd") {
      if (value == "on") {
        options.ccd = true;
      } else if (value == "off") {
        options.ccd = false;
      } else {
        throw std::runtime_error("invalid ccd mode: " + std::string(value));
      }
    } else if (key == "--expect-tunnel") {
      if (value == "on") {
        options.expectTunnel = true;
      } else if (value == "off") {
        options.expectTunnel = false;
      } else {
        throw std::runtime_error("invalid tunnel expectation: " +
                                 std::string(value));
      }
    } else if (key == "--filter-pair") {
      if (value == "on") {
        options.filterPair = true;
      } else if (value == "off") {
        options.filterPair = false;
      } else {
        throw std::runtime_error("invalid filter pair mode: " +
                                 std::string(value));
      }
    } else if (key == "--fracture-seed") {
      options.fractureSeed = parseUInt64(value, "fracture seed");
    } else if (key == "--fragments") {
      options.fragmentCount = parseInt(value, "fragment count");
    } else if (key == "--burst-speed") {
      options.burstSpeed = parseFloat(value, "burst speed");
    } else if (key == "--output") {
      options.output = value;
    } else {
      throw std::runtime_error("unknown argument: " + std::string(key));
    }
  }
  if (options.scenario != "freefall" && options.scenario != "drop" &&
      options.scenario != "stack" &&
      options.scenario != "ccd" && options.scenario != "stress" &&
      options.scenario != "body_modes" &&
      options.scenario != "material_slide" &&
      options.scenario != "material_bounce" &&
      options.scenario != "collision_filter" &&
      options.scenario != "sensor_trigger" &&
      options.scenario != "damping" &&
      options.scenario != "density_impact" &&
      options.scenario != "fracture_drop" &&
      options.scenario != "fracture_burst") {
    throw std::runtime_error("unknown scenario: " + options.scenario);
  }
  if (options.hz < 15 || options.hz > 240 || options.collisionSteps < 1 ||
      options.collisionSteps > 8 || options.velocitySteps < 2 ||
      options.velocitySteps > 30 || options.positionSteps < 1 ||
      options.positionSteps > 8 || options.bodyCount < 1 ||
      options.bodyCount > 512 || options.steps < 1 || options.steps > 2400 ||
      options.recreateCount < 1 || options.recreateCount > 20 ||
      options.friction < 0.0f || options.friction > 1.0f ||
      options.restitution < 0.0f || options.restitution > 1.0f ||
      options.density < 0.01f || options.density > 100000.0f ||
      options.linearDamping < 0.0f || options.linearDamping > 10.0f ||
      options.angularDamping < 0.0f || options.angularDamping > 10.0f ||
      options.gravityFactor < 0.0f || options.gravityFactor > 10.0f ||
      options.fragmentCount < 1 || options.fragmentCount > 256 ||
      options.burstSpeed < 0.0f || options.burstSpeed > 20.0f) {
    throw std::runtime_error("trial parameters are outside the bounded range");
  }
  if (options.output.empty()) {
    throw std::runtime_error("--output is required");
  }
  return options;
}

class JoltRuntime final {
public:
  JoltRuntime() {
    JPH::RegisterDefaultAllocator();
    previousAllocate_ = JPH::Allocate;
    previousReallocate_ = JPH::Reallocate;
    previousFree_ = JPH::Free;
    previousAlignedAllocate_ = JPH::AlignedAllocate;
    previousAlignedFree_ = JPH::AlignedFree;
    JPH::Allocate = trackedAllocate;
    JPH::Reallocate = trackedReallocate;
    JPH::Free = trackedFree;
    JPH::AlignedAllocate = trackedAlignedAllocate;
    JPH::AlignedFree = trackedAlignedFree;
    JPH::Factory::sInstance = new JPH::Factory();
    JPH::RegisterTypes();
  }
  ~JoltRuntime() {
    JPH::UnregisterTypes();
    delete JPH::Factory::sInstance;
    JPH::Factory::sInstance = nullptr;
    JPH::Allocate = previousAllocate_;
    JPH::Reallocate = previousReallocate_;
    JPH::Free = previousFree_;
    JPH::AlignedAllocate = previousAlignedAllocate_;
    JPH::AlignedFree = previousAlignedFree_;
  }
  JoltRuntime(const JoltRuntime&) = delete;
  JoltRuntime& operator=(const JoltRuntime&) = delete;

private:
  JPH::AllocateFunction previousAllocate_ = nullptr;
  JPH::ReallocateFunction previousReallocate_ = nullptr;
  JPH::FreeFunction previousFree_ = nullptr;
  JPH::AlignedAllocateFunction previousAlignedAllocate_ = nullptr;
  JPH::AlignedFreeFunction previousAlignedFree_ = nullptr;
};

class TrialWorld final {
public:
  explicit TrialWorld(bool allowFilteredPair)
      : objectPairFilter_(allowFilteredPair),
        tempAllocator_(16 * 1024 * 1024),
        jobSystem_(JPH::cMaxPhysicsJobs, JPH::cMaxPhysicsBarriers, 2) {
    physics_.Init(1024, 0, 32768, 8192, broadPhaseMap_,
                  objectVsBroadPhaseFilter_, objectPairFilter_);
    physics_.SetContactListener(&contactCounter_);
    physics_.SetGravity(JPH::Vec3(0.0f, -9.81f, 0.0f));
  }

  ~TrialWorld() {
    auto& bodies = physics_.GetBodyInterface();
    for (const auto& sample : samples_) {
      bodies.RemoveBody(sample.id);
      bodies.DestroyBody(sample.id);
    }
    for (const auto& id : extraStatics_) {
      bodies.RemoveBody(id);
      bodies.DestroyBody(id);
    }
    if (!floor_.IsInvalid()) {
      bodies.RemoveBody(floor_);
      bodies.DestroyBody(floor_);
    }
  }

  TrialWorld(const TrialWorld&) = delete;
  TrialWorld& operator=(const TrialWorld&) = delete;

  void build(const Options& options) {
    friction_ = options.friction;
    restitution_ = options.restitution;
    density_ = options.density;
    linearDamping_ = options.linearDamping;
    angularDamping_ = options.angularDamping;
    gravityFactor_ = options.gravityFactor;
    useCcd_ = options.ccd;
    auto solverSettings = physics_.GetPhysicsSettings();
    solverSettings.mNumVelocitySteps =
        static_cast<JPH::uint>(options.velocitySteps);
    solverSettings.mNumPositionSteps =
        static_cast<JPH::uint>(options.positionSteps);
    physics_.SetPhysicsSettings(solverSettings);
    if (options.scenario != "freefall" && options.scenario != "damping" &&
        options.scenario != "density_impact" &&
        options.scenario != "sensor_trigger") {
      makeFloor();
    }
    if (options.scenario == "freefall") {
      addBody(new JPH::SphereShape(0.5f), JPH::RVec3(0.0f, 10.0f, 0.0f),
              "sphere", 0.5f);
    } else if (options.scenario == "damping") {
      addBody(new JPH::SphereShape(0.5f), JPH::RVec3(0.0f, 10.0f, 0.0f),
              "sphere", 0.5f, false, JPH::Vec3(10.0f, 0.0f, 0.0f),
              density_, JPH::Vec3(0.0f, 5.0f, 0.0f));
    } else if (options.scenario == "density_impact") {
      friction_ = 0.0f;
      restitution_ = 1.0f;
      gravityFactor_ = 0.0f;
      useCcd_ = true;
      addBody(new JPH::SphereShape(0.5f), JPH::RVec3(-2.0f, 10.0f, 0.0f),
              "sphere", 0.5f, true, JPH::Vec3(100.0f, 0.0f, 0.0f), density_);
      addBody(new JPH::SphereShape(0.5f), JPH::RVec3(2.0f, 10.0f, 0.0f),
              "sphere", 0.5f, false, JPH::Vec3::sZero(), 1000.0f);
    } else if (options.scenario == "collision_filter") {
      gravityFactor_ = 0.0f;
      friction_ = 0.0f;
      restitution_ = 1.0f;
      useCcd_ = false;
      addBody(new JPH::SphereShape(0.5f), JPH::RVec3(-2.0f, 2.0f, 0.0f),
              "sphere", 0.5f, false, JPH::Vec3(3.0f, 0.0f, 0.0f),
              density_, JPH::Vec3::sZero(), Layers::Moving);
      addBody(new JPH::SphereShape(0.5f), JPH::RVec3(2.0f, 2.0f, 0.0f),
              "sphere", 0.5f, false, JPH::Vec3(-3.0f, 0.0f, 0.0f),
              density_, JPH::Vec3::sZero(), Layers::Filtered);
    } else if (options.scenario == "sensor_trigger") {
      gravityFactor_ = 0.0f;
      friction_ = 0.0f;
      restitution_ = 0.0f;
      auto sensorShape =
          JPH::ShapeRefC(new JPH::BoxShape(JPH::Vec3(0.75f, 0.75f, 0.75f)));
      JPH::BodyCreationSettings sensorSettings(
          sensorShape.GetPtr(), JPH::RVec3(0.0f, 0.5f, 0.0f),
          JPH::Quat::sIdentity(), JPH::EMotionType::Static, Layers::Sensor);
      sensorSettings.mIsSensor = true;
      const JPH::BodyID sensor = createBody(sensorSettings);
      addBody(new JPH::SphereShape(0.25f), JPH::RVec3(-4.0f, 0.5f, 0.0f),
              "sphere", 0.25f, false, JPH::Vec3(8.0f, 0.0f, 0.0f),
              density_, JPH::Vec3::sZero(), Layers::Moving);
      samples_.push_back({sensor, "box", 0.75f, "sensor"});
    } else if (options.scenario == "drop") {
      addBody(new JPH::SphereShape(0.5f), JPH::RVec3(0.0f, 4.0f, 0.0f),
              "sphere", 0.5f);
    } else if (options.scenario == "stack") {
      for (int index = 0; index < options.bodyCount; ++index) {
        addBody(new JPH::BoxShape(JPH::Vec3(0.5f, 0.5f, 0.5f)),
                JPH::RVec3(0.0f, 0.52f + 1.02f * index, 0.0f), "box",
                0.5f);
      }
    } else if (options.scenario == "ccd") {
      gravityFactor_ = 0.0f;
      auto wallShape = JPH::ShapeRefC(
          new JPH::BoxShape(JPH::Vec3(0.05f, 2.0f, 2.0f)));
      JPH::BodyCreationSettings wallSettings(
          wallShape.GetPtr(), JPH::RVec3(0.0f, 1.0f, 0.0f),
          JPH::Quat::sIdentity(), JPH::EMotionType::Static, Layers::Static);
      extraStatics_.push_back(createBody(wallSettings));
      addBody(new JPH::SphereShape(0.25f), JPH::RVec3(-3.0f, 0.5f, 0.0f),
              "sphere", 0.25f, options.ccd, JPH::Vec3(180.0f, 0.0f, 0.0f));
    } else if (options.scenario == "body_modes") {
      auto wallShape = JPH::ShapeRefC(
          new JPH::BoxShape(JPH::Vec3(0.1f, 1.5f, 1.5f)));
      JPH::BodyCreationSettings wallSettings(
          wallShape.GetPtr(), JPH::RVec3(4.0f, 1.5f, 0.0f),
          JPH::Quat::sIdentity(), JPH::EMotionType::Static, Layers::Static);
      const JPH::BodyID wall = createBody(wallSettings);

      addBody(new JPH::SphereShape(0.5f), JPH::RVec3(0.0f, 0.5f, 0.0f),
              "sphere", 0.5f);
      auto kinematicShape = JPH::ShapeRefC(
          new JPH::BoxShape(JPH::Vec3(0.25f, 0.25f, 0.25f)));
      JPH::BodyCreationSettings kinematicSettings(
          kinematicShape.GetPtr(), JPH::RVec3(-4.0f, 0.5f, 0.0f),
          JPH::Quat::sIdentity(), JPH::EMotionType::Kinematic, Layers::Moving);
      kinematicBody_ = createBody(kinematicSettings);
      samples_.push_back({kinematicBody_, "box", 0.25f, "kinematic"});
      samples_.push_back({wall, "box", 0.1f, "static"});
    } else if (options.scenario == "fracture_drop" ||
               options.scenario == "fracture_burst") {
      buildFracture(options);
    } else if (options.scenario == "material_slide") {
      addBody(new JPH::BoxShape(JPH::Vec3(0.5f, 0.5f, 0.5f)),
              JPH::RVec3(0.0f, 0.5f, 0.0f), "box", 0.5f, false,
              JPH::Vec3(8.0f, 0.0f, 0.0f));
    } else if (options.scenario == "material_bounce") {
      addBody(new JPH::SphereShape(0.5f), JPH::RVec3(0.0f, 3.0f, 0.0f),
              "sphere", 0.5f);
    } else {
      const int side = static_cast<int>(std::ceil(std::cbrt(
          static_cast<double>(options.bodyCount))));
      for (int index = 0; index < options.bodyCount; ++index) {
        const int x = index % side;
        const int z = (index / side) % side;
        const int y = index / (side * side);
        const float center = static_cast<float>(side - 1) * 0.5f;
        const JPH::RVec3 position(
            (static_cast<float>(x) - center) * 1.1f,
            0.55f + static_cast<float>(y) * 1.1f,
            (static_cast<float>(z) - center) * 1.1f);
        addBody(new JPH::BoxShape(JPH::Vec3(0.5f, 0.5f, 0.5f)), position,
                "box", 0.5f);
      }
    }
    physics_.OptimizeBroadPhase();
  }

  void run(const Options& options) {
    const float deltaSeconds = 1.0f / static_cast<float>(options.hz);
    const int sampleInterval =
        options.scenario == "material_slide" ||
                options.scenario == "material_bounce" ||
                options.scenario == "damping" ||
        options.scenario == "density_impact" ||
                options.scenario == "collision_filter" ||
                options.scenario == "sensor_trigger" ||
                options.scenario == "fracture_drop" ||
                options.scenario == "fracture_burst"
            ? 1
            : std::max(1, options.steps / 48);
    openCapture(options);
    writeSample(0);
    const std::uint64_t allocationsBefore =
        joltAllocationCount.load(std::memory_order_relaxed);
    const std::uint64_t reallocationsBefore =
        joltReallocationCount.load(std::memory_order_relaxed);
    const std::uint64_t bytesAllocatedBefore =
        joltAllocatedBytes.load(std::memory_order_relaxed);
    const auto started = std::chrono::steady_clock::now();
    for (int step = 1; step <= options.steps; ++step) {
      if (options.scenario == "body_modes") {
        const float targetX = std::min(-4.0f + 0.05f * step, 2.0f);
        physics_.GetBodyInterface().MoveKinematic(
            kinematicBody_, JPH::RVec3(targetX, 0.5f, 0.0f),
            JPH::Quat::sIdentity(), deltaSeconds);
      }
      physics_.Update(deltaSeconds, options.collisionSteps, &tempAllocator_,
                      &jobSystem_);
      if (step % sampleInterval == 0 || step == options.steps) {
        writeSample(step);
      }
    }
    elapsedMilliseconds_ = std::chrono::duration<double, std::milli>(
                               std::chrono::steady_clock::now() - started)
                               .count();
    stepAllocationCount_ =
        joltAllocationCount.load(std::memory_order_relaxed) - allocationsBefore;
    stepReallocationCount_ =
        joltReallocationCount.load(std::memory_order_relaxed) - reallocationsBefore;
    stepAllocatedBytes_ =
        joltAllocatedBytes.load(std::memory_order_relaxed) - bytesAllocatedBefore;
    capture_.close();
  }

  void report(const Options& options) const {
    const auto& bodies = physics_.GetBodyInterface();
    const auto firstPosition = bodies.GetCenterOfMassPosition(samples_.front().id);
    const auto firstVelocity = bodies.GetLinearVelocity(samples_.front().id);
    float minimumY = std::numeric_limits<float>::max();
    float maximumAbsCoordinate = 0.0f;
    for (const auto& sample : samples_) {
      const auto position = bodies.GetCenterOfMassPosition(sample.id);
      minimumY = std::min(minimumY, position.GetY());
      maximumAbsCoordinate = std::max(
          maximumAbsCoordinate,
          std::max({std::abs(position.GetX()), std::abs(position.GetY()),
                    std::abs(position.GetZ())}));
    }
    std::cout << std::setprecision(9) << "{\"scenario\":\"" << options.scenario
              << "\",\"hz\":" << options.hz
              << ",\"collision_steps\":" << options.collisionSteps
              << ",\"velocity_steps\":" << options.velocitySteps
              << ",\"position_steps\":" << options.positionSteps
              << ",\"friction\":" << friction_
              << ",\"restitution\":" << restitution_
              << ",\"density\":" << density_
              << ",\"linear_damping\":" << linearDamping_
              << ",\"angular_damping\":" << angularDamping_
              << ",\"gravity_factor\":" << gravityFactor_
              << ",\"ccd\":" << (useCcd_ ? "true" : "false")
              << ",\"filter_pair\":"
              << (options.filterPair ? "true" : "false")
              << ",\"contact_added\":" << contactCounter_.contactAdded()
              << ",\"contact_persisted\":"
              << contactCounter_.contactPersisted()
              << ",\"sensor_contact_added\":"
              << contactCounter_.sensorContactAdded()
              << ",\"sensor_contact_persisted\":"
              << contactCounter_.sensorContactPersisted()
              << ",\"contact_removed\":"
              << contactCounter_.contactRemoved()
              << ",\"steps\":" << options.steps
              << ",\"bodies\":" << samples_.size()
              << ",\"elapsed_ms\":" << elapsedMilliseconds_
              << ",\"step_allocations\":" << stepAllocationCount_
              << ",\"step_reallocations\":" << stepReallocationCount_
              << ",\"step_allocated_bytes\":" << stepAllocatedBytes_
              << ",\"min_y\":" << minimumY
              << ",\"max_abs_coordinate\":" << maximumAbsCoordinate
              << ",\"primary_x\":" << firstPosition.GetX()
              << ",\"primary_y\":" << firstPosition.GetY()
              << ",\"primary_z\":" << firstPosition.GetZ()
              << ",\"primary_vx\":" << firstVelocity.GetX()
              << ",\"primary_vy\":" << firstVelocity.GetY()
              << ",\"primary_vz\":" << firstVelocity.GetZ()
              << ",\"primary_omega_y\":"
              << bodies.GetAngularVelocity(samples_.front().id).GetY()
              << ",\"secondary_x\":"
              << (samples_.size() > 1
                      ? bodies.GetCenterOfMassPosition(samples_[1].id).GetX()
                      : 0.0)
              << ",\"secondary_vx\":"
              << (samples_.size() > 1
                      ? bodies.GetLinearVelocity(samples_[1].id).GetX()
                      : 0.0f)
              << ",\"fracture_seed\":" << options.fractureSeed
              << ",\"burst_speed\":" << options.burstSpeed
              << ",\"fragments_requested\":" << fractureRequested_
              << ",\"fragments_created\":" << fractureCreated_
              << ",\"fragments_dropped\":" << fractureDropped_
              << ",\"fragment_volume\":" << fractureVolume_
              << ",\"expected_volume\":" << fractureExpectedVolume_
              << "}\n";
  }

  bool passesInvariant(const Options& options) const {
    const auto& bodies = physics_.GetBodyInterface();
    const auto firstPosition = bodies.GetCenterOfMassPosition(samples_.front().id);
    const auto firstVelocity = bodies.GetLinearVelocity(samples_.front().id);
    const bool hasFloor = options.scenario != "freefall" &&
                          options.scenario != "damping" &&
                          options.scenario != "density_impact" &&
                          options.scenario != "sensor_trigger";
    for (const auto& sample : samples_) {
      const auto position = bodies.GetCenterOfMassPosition(sample.id);
      if (!std::isfinite(position.GetX()) || !std::isfinite(position.GetY()) ||
          !std::isfinite(position.GetZ()) ||
          (hasFloor && position.GetY() < -0.1)) {
        return false;
      }
    }
    if (options.scenario == "freefall") {
      constexpr float gravity = 9.81f;
      const float elapsed = static_cast<float>(options.steps) /
                            static_cast<float>(options.hz);
      const float deltaSeconds =
          1.0f / static_cast<float>(options.hz * options.collisionSteps);
      // Semi-implicit Euler advances velocity before position, so its
      // analytical position includes one extra half-step of acceleration.
      const float scaledGravity = gravity * options.gravityFactor;
      const float expectedY = 10.0f -
                              0.5f * scaledGravity * elapsed * elapsed -
                              0.5f * scaledGravity * elapsed * deltaSeconds;
      const float expectedVelocityY = -scaledGravity * elapsed;
      return std::abs(firstPosition.GetY() - expectedY) < 0.03f &&
             std::abs(firstVelocity.GetY() - expectedVelocityY) < 0.05f;
    }
    if (options.scenario == "drop") {
      return std::abs(firstPosition.GetY() - 0.5f) < 0.08f &&
             std::abs(firstVelocity.GetY()) < 0.25f;
    }
    if (options.scenario == "ccd") {
      return options.ccd ? firstPosition.GetX() < -0.20f
                         : (!options.expectTunnel ||
                            firstPosition.GetX() > 1.0f);
    }
    if (options.scenario == "body_modes") {
      const JPH::BodyInterface& bodyInterface = physics_.GetBodyInterface();
      const JPH::RVec3 kinematicPosition =
          bodyInterface.GetPosition(samples_[1].id);
      const JPH::RVec3 staticPosition =
          bodyInterface.GetPosition(samples_[2].id);
      return std::abs(kinematicPosition.GetX() - 2.0f) < 0.05f &&
             std::abs(staticPosition.GetX() - 4.0f) < 1.0e-5f &&
             firstPosition.GetX() > 1.0f && firstPosition.GetX() < 3.6f;
    }
    if (options.scenario == "material_slide") {
      return firstPosition.GetY() > 0.35f &&
             std::abs(firstVelocity.GetX()) < 8.1f;
    }
    if (options.scenario == "material_bounce") {
      return firstPosition.GetY() > 0.4f && firstPosition.GetY() < 100.0f;
    }
    if (options.scenario == "damping") {
      const float angularVelocityY =
          bodies.GetAngularVelocity(samples_.front().id).GetY();
      return firstVelocity.GetX() > 0.0f && firstVelocity.GetX() <= 10.0f &&
             angularVelocityY > 0.0f && angularVelocityY <= 5.0f;
    }
    if (options.scenario == "density_impact") {
      const JPH::Vec3 secondaryVelocity =
          bodies.GetLinearVelocity(samples_[1].id);
      const float initialMomentum = options.density * 100.0f;
      const float finalMomentum = options.density * firstVelocity.GetX() +
                                  1000.0f * secondaryVelocity.GetX();
      const float initialEnergy = 0.5f * options.density * 10000.0f;
      const float finalEnergy =
          0.5f * options.density * firstVelocity.GetX() * firstVelocity.GetX() +
          500.0f * secondaryVelocity.GetX() * secondaryVelocity.GetX();
      return std::abs(firstVelocity.GetX() - 100.0f) > 0.01f &&
             std::abs(finalMomentum - initialMomentum) <=
                 std::max(1.0f, initialMomentum * 0.01f) &&
             finalEnergy <= initialEnergy * 1.01f;
    }
    if (options.scenario == "collision_filter") {
      const JPH::RVec3 secondPosition =
          bodies.GetCenterOfMassPosition(samples_[1].id);
      const JPH::Vec3 secondVelocity =
          bodies.GetLinearVelocity(samples_[1].id);
      if (options.filterPair) {
        return firstPosition.GetX() < secondPosition.GetX() &&
               firstVelocity.GetX() < -2.5f && secondVelocity.GetX() > 2.5f &&
               contactCounter_.contactAdded() > 0;
      }
      return firstPosition.GetX() > secondPosition.GetX() &&
             firstVelocity.GetX() > 2.5f && secondVelocity.GetX() < -2.5f &&
             contactCounter_.contactAdded() == 0;
    }
    if (options.scenario == "sensor_trigger") {
      return firstPosition.GetX() > 3.5f && firstVelocity.GetX() > 7.5f &&
             contactCounter_.sensorContactAdded() > 0 &&
             contactCounter_.contactRemoved() > 0;
    }
    if (options.scenario == "fracture_drop" ||
        options.scenario == "fracture_burst") {
      if (fractureCreated_ < 1 || fractureDropped_ != 0 ||
          fractureCreated_ != fractureRequested_ ||
          !(fractureExpectedVolume_ > 0.0)) {
        return false;
      }
      const double volumeError =
          std::abs(fractureVolume_ - fractureExpectedVolume_) /
          fractureExpectedVolume_;
      if (volumeError > 0.02) {
        return false;
      }
      float maximumSpeed = 0.0f;
      float minimumX = std::numeric_limits<float>::max();
      float maximumX = -std::numeric_limits<float>::max();
      for (const auto& sample : samples_) {
        const JPH::Vec3 velocity = bodies.GetLinearVelocity(sample.id);
        maximumSpeed = std::max(maximumSpeed, velocity.Length());
        const JPH::RVec3 position =
            bodies.GetCenterOfMassPosition(sample.id);
        minimumX = std::min(minimumX, static_cast<float>(position.GetX()));
        maximumX = std::max(maximumX, static_cast<float>(position.GetX()));
      }
      const float speedLimit =
          options.scenario == "fracture_drop" ? 1.0f : 2.0f;
      if (maximumSpeed > speedLimit) {
        return false;
      }
      if (options.scenario == "fracture_burst" &&
          maximumX - minimumX < 1.0f) {
        return false;
      }
      return true;
    }
    return true;
  }

private:
  void makeFloor() {
    JPH::ShapeRefC floorShape(
        new JPH::BoxShape(JPH::Vec3(100.0f, 0.5f, 100.0f)));
    JPH::BodyCreationSettings floorSettings(
        floorShape.GetPtr(), JPH::RVec3(0.0f, -0.5f, 0.0f),
        JPH::Quat::sIdentity(), JPH::EMotionType::Static, Layers::Static);
    floor_ = createBody(floorSettings);
  }

  void buildFracture(const Options& options) {
    FractureLab::FractureSettings settings;
    settings.seed = options.fractureSeed;
    settings.fragmentCount = options.fragmentCount;
    settings.halfExtentX = 0.5;
    settings.halfExtentY = 0.5;
    settings.halfExtentZ = 0.5;
    FractureLab::FractureResult result;
    std::string error;
    if (!FractureLab::generateFracture3D(settings, result, error)) {
      throw std::runtime_error("fracture generation failed: " + error);
    }
    fractureRequested_ = options.fragmentCount;
    fractureDropped_ = result.droppedFragments;
    fractureVolume_ = result.totalVolume;
    fractureExpectedVolume_ = result.expectedVolume;
    const JPH::RVec3 center(0.0f, 3.0f, 0.0f);
    const bool burst = options.scenario == "fracture_burst";
    for (std::size_t index = 0; index < result.fragments.size(); ++index) {
      const FractureLab::Fragment3D& fragment = result.fragments[index];
      std::vector<JPH::Vec3> points;
      points.reserve(fragment.points.size());
      for (const FractureLab::Vec3& point : fragment.points) {
        points.emplace_back(static_cast<float>(point.x),
                            static_cast<float>(point.y),
                            static_cast<float>(point.z));
      }
      JPH::ConvexHullShapeSettings shapeSettings(
          points.data(), static_cast<int>(points.size()), 0.02f);
      shapeSettings.mDensity = density_;
      JPH::ShapeSettings::ShapeResult shapeResult = shapeSettings.Create();
      if (shapeResult.HasError()) {
        const JPH::String& hullError = shapeResult.GetError();
        throw std::runtime_error(
            "Jolt convex hull creation failed: " +
            std::string(hullError.begin(), hullError.end()));
      }
      JPH::ShapeRefC shape(shapeResult.Get());
      const float radius = static_cast<float>(std::cbrt(
          3.0 * fragment.volume / (4.0 * 3.141592653589793)));
      JPH::Vec3 velocity = JPH::Vec3::sZero();
      if (burst && options.burstSpeed > 0.0f) {
        FractureLab::Vec3 direction = fragment.centroid;
        const double length = direction.length();
        if (length < 1e-9) {
          const double angle = static_cast<double>(index) * 2.399963229728653;
          direction = {std::sin(angle), 0.5 * std::cos(angle * 1.7),
                       std::cos(angle)};
        } else {
          direction = direction * (1.0 / length);
        }
        velocity = JPH::Vec3(static_cast<float>(direction.x),
                             static_cast<float>(direction.y),
                             static_cast<float>(direction.z)) *
                   options.burstSpeed;
      }
      // addBody takes ownership of a raw shape pointer (as with the `new`
      // shapes elsewhere); the local ShapeRefC releases its reference when
      // addBody's own ShapeRefC takes over.
      // Bypass addBody(): its dynamic_cast<ConvexShape*> crashes on
      // library-constructed ConvexHullShape objects in this toolchain
      // ("Access violation - no RTTI data!"). Density is set through the
      // shape settings above instead, mirroring addBody's other fields.
      JPH::BodyCreationSettings bodySettings(
          shape.GetPtr(), center, JPH::Quat::sIdentity(),
          JPH::EMotionType::Dynamic, Layers::Moving);
      bodySettings.mFriction = friction_;
      bodySettings.mRestitution = restitution_;
      bodySettings.mLinearDamping = linearDamping_;
      bodySettings.mAngularDamping = angularDamping_;
      bodySettings.mGravityFactor = gravityFactor_;
      const JPH::BodyID bodyId = createBody(bodySettings);
      physics_.GetBodyInterface().SetLinearVelocity(bodyId, velocity);
      samples_.push_back({bodyId, "convex", radius});
    }
    fractureCreated_ = static_cast<int>(result.fragments.size());
    if (fractureCreated_ < 1) {
      throw std::runtime_error("fracture produced no bodies");
    }
  }

  JPH::BodyID createBody(const JPH::BodyCreationSettings& settings) {
    auto& bodies = physics_.GetBodyInterface();
    JPH::Body* body = bodies.CreateBody(settings);
    if (body == nullptr) {
      throw std::runtime_error("Jolt failed to create a body");
    }
    const JPH::BodyID id = body->GetID();
    const bool activate = settings.mMotionType == JPH::EMotionType::Dynamic;
    bodies.AddBody(id, activate ? JPH::EActivation::Activate
                                : JPH::EActivation::DontActivate);
    return id;
  }

  void addBody(JPH::Shape* rawShape, const JPH::RVec3& position,
               const char* shapeName, float radius, bool linearCast = false,
               JPH::Vec3 initialVelocity = JPH::Vec3::sZero(),
               float density = -1.0f,
               JPH::Vec3 initialAngularVelocity = JPH::Vec3::sZero(),
               JPH::ObjectLayer objectLayer = Layers::Moving) {
    if (auto* convexShape = dynamic_cast<JPH::ConvexShape*>(rawShape)) {
      convexShape->SetDensity(density < 0.0f ? density_ : density);
    }
    JPH::ShapeRefC shape(rawShape);
    JPH::BodyCreationSettings settings(
        shape.GetPtr(), position, JPH::Quat::sIdentity(), JPH::EMotionType::Dynamic,
        objectLayer);
    settings.mFriction = friction_;
    settings.mRestitution = restitution_;
    settings.mLinearDamping = linearDamping_;
    settings.mAngularDamping = angularDamping_;
    settings.mGravityFactor = gravityFactor_;
    if (linearCast) {
      settings.mMotionQuality = JPH::EMotionQuality::LinearCast;
    }
    const JPH::BodyID id = createBody(settings);
    physics_.GetBodyInterface().SetLinearVelocity(id, initialVelocity);
    physics_.GetBodyInterface().SetAngularVelocity(id, initialAngularVelocity);
    samples_.push_back({id, shapeName, radius});
  }

  void openCapture(const Options& options) {
    if (!options.output.parent_path().empty()) {
      std::filesystem::create_directories(options.output.parent_path());
    }
    capture_.open(options.output, std::ios::binary | std::ios::trunc);
    if (!capture_) {
      throw std::runtime_error("cannot create capture: " + options.output.string());
    }
    capture_ << "step,id,x,y,z,vx,vy,vz,wx,wy,wz,shape,radius,motion_type\n";
  }

  void writeSample(int step) {
    const auto& bodies = physics_.GetBodyInterface();
    for (std::size_t index = 0; index < samples_.size(); ++index) {
      const auto& sample = samples_[index];
      const auto position = bodies.GetCenterOfMassPosition(sample.id);
      const auto velocity = bodies.GetLinearVelocity(sample.id);
      const auto angularVelocity = bodies.GetAngularVelocity(sample.id);
      capture_ << step << ',' << index << ',' << std::setprecision(9)
               << position.GetX() << ',' << position.GetY() << ','
               << position.GetZ() << ',' << velocity.GetX() << ','
               << velocity.GetY() << ',' << velocity.GetZ() << ','
               << angularVelocity.GetX() << ',' << angularVelocity.GetY() << ','
               << angularVelocity.GetZ() << ','
                << sample.shape << ',' << sample.radius << ','
                << sample.motionType << '\n';
    }
  }

  BroadPhaseLayerMap broadPhaseMap_;
  ObjectVsBroadPhaseFilter objectVsBroadPhaseFilter_;
  ObjectPairFilter objectPairFilter_;
  ContactCounter contactCounter_;
  JPH::PhysicsSystem physics_;
  JPH::TempAllocatorImpl tempAllocator_;
  JPH::JobSystemThreadPool jobSystem_;
  JPH::BodyID floor_;
  JPH::BodyID kinematicBody_;
  float friction_ = 0.7f;
  float restitution_ = 0.0f;
  float density_ = 1000.0f;
  float linearDamping_ = 0.0f;
  float angularDamping_ = 0.0f;
  float gravityFactor_ = 1.0f;
  bool useCcd_ = false;
  std::vector<Sample> samples_;
  std::vector<JPH::BodyID> extraStatics_;
  std::ofstream capture_;
  double elapsedMilliseconds_ = 0.0;
  int fractureRequested_ = 0;
  int fractureCreated_ = 0;
  int fractureDropped_ = 0;
  double fractureVolume_ = 0.0;
  double fractureExpectedVolume_ = 0.0;
  std::uint64_t stepAllocationCount_ = 0;
  std::uint64_t stepReallocationCount_ = 0;
  std::uint64_t stepAllocatedBytes_ = 0;
};

} // namespace

int main(int argc, char** argv) {
  try {
    const Options options = parseOptions(argc, argv);
    JoltRuntime runtime;
    const std::size_t allocatorBaseline =
        liveJoltBytes.load(std::memory_order_relaxed);
    std::size_t maximumWorldBytes = 0;
    bool leakFree = true;
    for (int cycle = 0; cycle < options.recreateCount; ++cycle) {
      resetPeakToCurrent();
      {
        TrialWorld world(options.filterPair);
        world.build(options);
        world.run(options);
        const bool passed = world.passesInvariant(options);
        if (cycle + 1 == options.recreateCount) {
          world.report(options);
        }
        if (!passed) {
          std::cerr << "scenario invariant failed: " << options.scenario
                    << '\n';
          return 1;
        }
        maximumWorldBytes = std::max(
            maximumWorldBytes,
            peakJoltBytes.load(std::memory_order_relaxed) - allocatorBaseline);
      }
      if (liveJoltBytes.load(std::memory_order_relaxed) != allocatorBaseline) {
        leakFree = false;
      }
    }
    const std::size_t liveAfterCycles =
        liveJoltBytes.load(std::memory_order_relaxed);
    std::cout << "{\"allocator\":{\"recreate_count\":"
              << options.recreateCount << ",\"baseline_live_bytes\":"
              << allocatorBaseline << ",\"live_bytes_after_cycles\":"
              << liveAfterCycles << ",\"peak_live_bytes_above_baseline\":"
              << maximumWorldBytes << ",\"allocation_count\":"
              << joltAllocationCount.load(std::memory_order_relaxed)
              << ",\"temp_allocator_bytes\":" << 16 * 1024 * 1024
              << ",\"reallocation_count\":"
              << joltReallocationCount.load(std::memory_order_relaxed)
              << ",\"free_count\":"
              << joltFreeCount.load(std::memory_order_relaxed)
              << ",\"leak_free\":" << (leakFree ? "true" : "false")
              << "}}\n";
    if (!leakFree) {
      return 1;
    }
    return 0;
  } catch (const std::exception& exception) {
    std::cerr << "Physics3DLabRunner: " << exception.what() << '\n';
    return 2;
  }
}
