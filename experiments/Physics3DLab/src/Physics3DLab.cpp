#include <Jolt/Jolt.h>
#include <Jolt/RegisterTypes.h>
#include <Jolt/Core/Factory.h>
#include <Jolt/Core/JobSystemThreadPool.h>
#include <Jolt/Core/Memory.h>
#include <Jolt/Core/TempAllocator.h>
#include <Jolt/Physics/Body/BodyCreationSettings.h>
#include <Jolt/Physics/Collision/Shape/BoxShape.h>
#include <Jolt/Physics/Collision/Shape/SphereShape.h>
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
constexpr JPH::uint Count = 2;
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
    return objectLayer == Layers::Moving ||
           broadPhaseLayer == BroadPhaseLayers::Moving;
  }
};

class ObjectPairFilter final : public JPH::ObjectLayerPairFilter {
public:
  bool ShouldCollide(JPH::ObjectLayer first,
                     JPH::ObjectLayer second) const override {
    return first == Layers::Moving || second == Layers::Moving;
  }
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
  std::filesystem::path output;
};

struct Sample {
  JPH::BodyID id;
  const char* shape = "box";
  float radius = 0.5f;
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

Options parseOptions(int argc, char** argv) {
  Options options;
  for (int index = 1; index < argc; ++index) {
    const std::string_view key(argv[index]);
    if (key == "--help") {
      std::cout << "Physics3DLabRunner --scenario freefall|drop|stack|ccd|stress "
                   "--hz N --collision-steps N --velocity-steps N "
                   "--position-steps N --bodies N --steps N "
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
    } else if (key == "--output") {
      options.output = value;
    } else {
      throw std::runtime_error("unknown argument: " + std::string(key));
    }
  }
  if (options.scenario != "freefall" && options.scenario != "drop" &&
      options.scenario != "stack" &&
      options.scenario != "ccd" && options.scenario != "stress") {
    throw std::runtime_error("unknown scenario: " + options.scenario);
  }
  if (options.hz < 15 || options.hz > 240 || options.collisionSteps < 1 ||
      options.collisionSteps > 8 || options.velocitySteps < 2 ||
      options.velocitySteps > 30 || options.positionSteps < 1 ||
      options.positionSteps > 8 || options.bodyCount < 1 ||
      options.bodyCount > 512 || options.steps < 1 || options.steps > 2400 ||
      options.recreateCount < 1 || options.recreateCount > 20) {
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
  TrialWorld()
      : tempAllocator_(16 * 1024 * 1024),
        jobSystem_(JPH::cMaxPhysicsJobs, JPH::cMaxPhysicsBarriers, 2) {
    physics_.Init(1024, 0, 32768, 8192, broadPhaseMap_,
                  objectVsBroadPhaseFilter_, objectPairFilter_);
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
    auto solverSettings = physics_.GetPhysicsSettings();
    solverSettings.mNumVelocitySteps =
        static_cast<JPH::uint>(options.velocitySteps);
    solverSettings.mNumPositionSteps =
        static_cast<JPH::uint>(options.positionSteps);
    physics_.SetPhysicsSettings(solverSettings);
    if (options.scenario != "freefall") {
      makeFloor();
    }
    if (options.scenario == "freefall") {
      addBody(new JPH::SphereShape(0.5f), JPH::RVec3(0.0f, 10.0f, 0.0f),
              "sphere", 0.5f);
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
      auto wallShape = JPH::ShapeRefC(
          new JPH::BoxShape(JPH::Vec3(0.05f, 2.0f, 2.0f)));
      JPH::BodyCreationSettings wallSettings(
          wallShape.GetPtr(), JPH::RVec3(0.0f, 1.0f, 0.0f),
          JPH::Quat::sIdentity(), JPH::EMotionType::Static, Layers::Static);
      extraStatics_.push_back(createBody(wallSettings));
      addBody(new JPH::SphereShape(0.25f), JPH::RVec3(-3.0f, 0.5f, 0.0f),
              "sphere", 0.25f, true, JPH::Vec3(180.0f, 0.0f, 0.0f));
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
    const int sampleInterval = std::max(1, options.steps / 48);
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
              << ",\"primary_vz\":" << firstVelocity.GetZ() << "}\n";
  }

  bool passesInvariant(const Options& options) const {
    const auto& bodies = physics_.GetBodyInterface();
    const auto firstPosition = bodies.GetCenterOfMassPosition(samples_.front().id);
    const auto firstVelocity = bodies.GetLinearVelocity(samples_.front().id);
    for (const auto& sample : samples_) {
      const auto position = bodies.GetCenterOfMassPosition(sample.id);
      if (!std::isfinite(position.GetX()) || !std::isfinite(position.GetY()) ||
          !std::isfinite(position.GetZ()) || position.GetY() < -0.1) {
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
      const float expectedY = 10.0f - 0.5f * gravity * elapsed * elapsed -
                              0.5f * gravity * elapsed * deltaSeconds;
      const float expectedVelocityY = -gravity * elapsed;
      return std::abs(firstPosition.GetY() - expectedY) < 0.03f &&
             std::abs(firstVelocity.GetY() - expectedVelocityY) < 0.05f;
    }
    if (options.scenario == "drop") {
      return std::abs(firstPosition.GetY() - 0.5f) < 0.08f &&
             std::abs(firstVelocity.GetY()) < 0.25f;
    }
    if (options.scenario == "ccd") {
      return firstPosition.GetX() < -0.20f;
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
               JPH::Vec3 initialVelocity = JPH::Vec3::sZero()) {
    JPH::ShapeRefC shape(rawShape);
    JPH::BodyCreationSettings settings(
        shape.GetPtr(), position, JPH::Quat::sIdentity(), JPH::EMotionType::Dynamic,
        Layers::Moving);
    settings.mFriction = 0.7f;
    settings.mRestitution = 0.0f;
    settings.mLinearDamping = 0.0f;
    settings.mAngularDamping = 0.0f;
    if (linearCast) {
      settings.mMotionQuality = JPH::EMotionQuality::LinearCast;
    }
    const JPH::BodyID id = createBody(settings);
    physics_.GetBodyInterface().SetLinearVelocity(id, initialVelocity);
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
    capture_ << "step,id,x,y,z,vx,vy,vz,shape,radius\n";
  }

  void writeSample(int step) {
    const auto& bodies = physics_.GetBodyInterface();
    for (std::size_t index = 0; index < samples_.size(); ++index) {
      const auto& sample = samples_[index];
      const auto position = bodies.GetCenterOfMassPosition(sample.id);
      const auto velocity = bodies.GetLinearVelocity(sample.id);
      capture_ << step << ',' << index << ',' << std::setprecision(9)
               << position.GetX() << ',' << position.GetY() << ','
               << position.GetZ() << ',' << velocity.GetX() << ','
               << velocity.GetY() << ',' << velocity.GetZ() << ','
               << sample.shape << ',' << sample.radius << '\n';
    }
  }

  BroadPhaseLayerMap broadPhaseMap_;
  ObjectVsBroadPhaseFilter objectVsBroadPhaseFilter_;
  ObjectPairFilter objectPairFilter_;
  JPH::PhysicsSystem physics_;
  JPH::TempAllocatorImpl tempAllocator_;
  JPH::JobSystemThreadPool jobSystem_;
  JPH::BodyID floor_;
  std::vector<Sample> samples_;
  std::vector<JPH::BodyID> extraStatics_;
  std::ofstream capture_;
  double elapsedMilliseconds_ = 0.0;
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
        TrialWorld world;
        world.build(options);
        world.run(options);
        if (!world.passesInvariant(options)) {
          std::cerr << "scenario invariant failed: " << options.scenario
                    << '\n';
          return 1;
        }
        maximumWorldBytes = std::max(
            maximumWorldBytes,
            peakJoltBytes.load(std::memory_order_relaxed) - allocatorBaseline);
        if (cycle + 1 == options.recreateCount) {
          world.report(options);
        }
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
