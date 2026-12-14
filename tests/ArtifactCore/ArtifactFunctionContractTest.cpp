#include <gtest/gtest.h>

#include <array>
#include <cstddef>
#include <memory>
#include <stdexcept>
#include <type_traits>
#include <utility>

import Core.ArtifactFunction;

using namespace ArtifactCore;

static_assert(!std::is_copy_constructible_v<ArtifactFunction<int()>>);
static_assert(!std::is_copy_assignable_v<ArtifactFunction<int()>>);
static_assert(std::is_nothrow_move_constructible_v<ArtifactFunction<int()>>);
static_assert(std::is_nothrow_move_assignable_v<ArtifactFunction<int()>>);

namespace {
struct CountedCallable {
    explicit CountedCallable(int& destroyCount) : destroyCount(&destroyCount) {}
    CountedCallable(CountedCallable&& other) noexcept
        : destroyCount(other.destroyCount) { other.destroyCount = nullptr; }
    ~CountedCallable() { if (destroyCount) ++*destroyCount; }

    int operator()() const { return 73; }
    int* destroyCount;
};

struct alignas(32) OverAlignedSmallCallable {
    int operator()() const { return value; }

    int value = 0;
};

static_assert(sizeof(OverAlignedSmallCallable) <= 32);
}

TEST(ArtifactFunctionContractTest, DefaultFunctionIsEmpty)
{
    ArtifactFunction<int()> function;
    EXPECT_FALSE(function);
    EXPECT_FALSE(static_cast<bool>(function));
}

TEST(ArtifactFunctionContractTest, StoresAndInvokesFunctionPointer)
{
    const auto add = [](int left, int right) { return left + right; };
    using FunctionPointer = int (*)(int, int);
    FunctionPointer pointer = +add;
    ArtifactFunction<int(int, int)> function(pointer);
    ASSERT_TRUE(function);
    EXPECT_EQ(function(17, 25), 42);
}

TEST(ArtifactFunctionContractTest, InvokesSmallCapturedCallable)
{
    int base = 9;
    ArtifactFunction<int(int)> function([base](int value) { return base + value; });
    EXPECT_EQ(function(4), 13);
}

TEST(ArtifactFunctionContractTest, StoresAndInvokesMoveOnlyInlineCallable)
{
    auto value = std::make_unique<int>(64);
    ArtifactFunction<int()> function(
        [owned = std::move(value)] { return *owned + 2; });

    EXPECT_FALSE(value);
    ASSERT_TRUE(function);
    EXPECT_EQ(function(), 66);
}

TEST(ArtifactFunctionContractTest, StoresAndInvokesMoveOnlyHeapCallable)
{
    auto value = std::make_unique<int>(67);
    std::array<int, 64> padding{};
    padding[29] = 3;
    ArtifactFunction<int()> function(
        [owned = std::move(value), padding] { return *owned + padding[29]; });

    EXPECT_FALSE(value);
    ASSERT_TRUE(function);
    EXPECT_EQ(function(), 70);
}

TEST(ArtifactFunctionContractTest, OverAlignedSmallCallableUsesSupportedStorage)
{
    if constexpr (alignof(OverAlignedSmallCallable) <= alignof(std::max_align_t)) {
        GTEST_SKIP() << "This platform's max_align_t supports the fixture alignment";
    }

    ArtifactFunction<int()> function(OverAlignedSmallCallable{91});

    ASSERT_TRUE(function);
    EXPECT_EQ(function(), 91);
}

TEST(ArtifactFunctionContractTest, ForwardsMoveOnlyReturnValue)
{
    ArtifactFunction<std::unique_ptr<int>(int)> function(
        [](int value) { return std::make_unique<int>(value + 1); });

    std::unique_ptr<int> result = function(41);

    ASSERT_NE(result, nullptr);
    EXPECT_EQ(*result, 42);
}

TEST(ArtifactFunctionContractTest, MutableCallableRetainsStateAcrossCalls)
{
    ArtifactFunction<int()> function([value = 0]() mutable { return ++value; });
    EXPECT_EQ(function(), 1);
    EXPECT_EQ(function(), 2);
    EXPECT_EQ(function(), 3);
}

TEST(ArtifactFunctionContractTest, ForwardsMutableReferenceArguments)
{
    ArtifactFunction<void(int&)> function([](int& value) { value *= 3; });
    int value = 14;
    function(value);
    EXPECT_EQ(value, 42);
}

TEST(ArtifactFunctionContractTest, SupportsVoidReturnSignature)
{
    int calls = 0;
    ArtifactFunction<void(int)> function([&calls](int amount) { calls += amount; });
    function(6);
    EXPECT_EQ(calls, 6);
}

TEST(ArtifactFunctionContractTest, AcceptsCallableWithConvertibleReturn)
{
    ArtifactFunction<double()> function([] { return 2; });
    EXPECT_DOUBLE_EQ(function(), 2.0);
}

TEST(ArtifactFunctionContractTest, ReferenceReturnPreservesAliasing)
{
    int value = 21;
    ArtifactFunction<int&()> function([&value]() -> int& { return value; });

    function() = 42;

    EXPECT_EQ(value, 42);
}

TEST(ArtifactFunctionContractTest, CallableExceptionPropagatesToCaller)
{
    ArtifactFunction<void()> function([] { throw std::runtime_error("function failure"); });

    EXPECT_THROW(function(), std::runtime_error);
}

TEST(ArtifactFunctionContractTest, LvalueCallableObservesExternalState)
{
    int calls = 0;
    auto callable = [&calls] { return ++calls; };
    ArtifactFunction<int()> function(callable);
    EXPECT_EQ(function(), 1);
    EXPECT_EQ(function(), 2);
    EXPECT_EQ(calls, 2);
}

TEST(ArtifactFunctionContractTest, MoveConstructionTransfersSmallCallable)
{
    ArtifactFunction<int()> source([value = 29] { return value; });
    ArtifactFunction<int()> destination(std::move(source));
    EXPECT_FALSE(source);
    ASSERT_TRUE(destination);
    EXPECT_EQ(destination(), 29);
}

TEST(ArtifactFunctionContractTest, MoveConstructedFromFunctionCanBeReused)
{
    ArtifactFunction<int()> source([value = 29] { return value; });
    ArtifactFunction<int()> destination(std::move(source));

    ASSERT_FALSE(source);
    source = ArtifactFunction<int()>([value = 47] { return value; });

    ASSERT_TRUE(source);
    ASSERT_TRUE(destination);
    EXPECT_EQ(source(), 47);
    EXPECT_EQ(destination(), 29);
}

TEST(ArtifactFunctionContractTest, MoveConstructionTransfersHeapCallableAndCaptureLifetime)
{
    auto target = std::make_shared<int>(61);
    std::weak_ptr<int> observed = target;
    std::array<int, 64> padding{};
    padding[47] = 5;
    ArtifactFunction<int()> source(
        [owned = std::move(target), padding] { return *owned + padding[47]; });

    ArtifactFunction<int()> destination(std::move(source));

    EXPECT_FALSE(source);
    EXPECT_FALSE(observed.expired());
    ASSERT_TRUE(destination);
    EXPECT_EQ(destination(), 66);
    destination = ArtifactFunction<int()>();
    EXPECT_TRUE(observed.expired());
}

TEST(ArtifactFunctionContractTest, MoveAssignmentClearsPreviousTarget)
{
    int destroyCount = 0;
    ArtifactFunction<int()> destination{CountedCallable(destroyCount)};
    ArtifactFunction<int()> source([value = 31] { return value; });
    destination = std::move(source);
    EXPECT_EQ(destroyCount, 1);
    EXPECT_FALSE(source);
    ASSERT_TRUE(destination);
    EXPECT_EQ(destination(), 31);
}

TEST(ArtifactFunctionContractTest, MoveAssignmentTransfersHeapStoredCallable)
{
    ArtifactFunction<int()> destination([value = 11] { return value; });
    std::array<int, 64> payload{};
    payload[53] = 79;
    ArtifactFunction<int()> source([payload] { return payload[53]; });

    destination = std::move(source);

    EXPECT_FALSE(source);
    ASSERT_TRUE(destination);
    EXPECT_EQ(destination(), 79);
}

TEST(ArtifactFunctionContractTest, MoveAssignedFromFunctionCanBeReused)
{
    ArtifactFunction<int()> source([value = 23] { return value; });
    ArtifactFunction<int()> destination([value = 5] { return value; });

    destination = std::move(source);
    ASSERT_FALSE(source);
    source = ArtifactFunction<int()>([value = 61] { return value; });

    ASSERT_TRUE(source);
    ASSERT_TRUE(destination);
    EXPECT_EQ(source(), 61);
    EXPECT_EQ(destination(), 23);
}

TEST(ArtifactFunctionContractTest, MoveAssignmentPreservesHeapCaptureLifetime)
{
    auto target = std::make_shared<int>(83);
    std::weak_ptr<int> observed = target;
    std::array<int, 64> padding{};
    ArtifactFunction<int()> source(
        [owned = std::move(target), padding] { return *owned + padding[0]; });
    ArtifactFunction<int()> destination([value = 1] { return value; });

    destination = std::move(source);

    EXPECT_FALSE(source);
    EXPECT_FALSE(observed.expired());
    EXPECT_EQ(destination(), 83);
    destination = ArtifactFunction<int()>();
    EXPECT_TRUE(observed.expired());
}

TEST(ArtifactFunctionContractTest, MoveAssignmentFromEmptyClearsTarget)
{
    ArtifactFunction<int()> destination([value = 37] { return value; });
    ArtifactFunction<int()> empty;
    destination = std::move(empty);
    EXPECT_FALSE(destination);
    EXPECT_FALSE(empty);
}

TEST(ArtifactFunctionContractTest, SelfMoveAssignmentPreservesCallable)
{
    ArtifactFunction<int()> function([value = 41] { return value; });
    function = std::move(function);
    ASSERT_TRUE(function);
    EXPECT_EQ(function(), 41);
}

TEST(ArtifactFunctionContractTest, HeapStoredCallableCanBeInvokedAndDestroyed)
{
    std::array<int, 64> values{};
    values[37] = 89;
    {
        ArtifactFunction<int()> function([values] { return values[37]; });
        ASSERT_TRUE(function);
        EXPECT_EQ(function(), 89);
    }
}

TEST(ArtifactFunctionContractTest, ClearDestroysCallableAndMakesFunctionEmpty)
{
    int destroyCount = 0;
    {
        ArtifactFunction<int()> function{CountedCallable(destroyCount)};
        EXPECT_TRUE(function);
        EXPECT_EQ(function(), 73);
        function = ArtifactFunction<int()>();
        EXPECT_FALSE(function);
    }
    EXPECT_EQ(destroyCount, 1);
}

TEST(ArtifactFunctionContractTest, SwapExchangesSmallCallables)
{
    ArtifactFunction<int()> first([value = 3] { return value; });
    ArtifactFunction<int()> second([value = 8] { return value; });
    first.swap(second);
    EXPECT_EQ(first(), 8);
    EXPECT_EQ(second(), 3);
}

TEST(ArtifactFunctionContractTest, SwapExchangesInlineAndHeapStoredCallables)
{
    ArtifactFunction<int()> inlineFunction([value = 12] { return value; });
    std::array<int, 64> values{};
    values[41] = 94;
    ArtifactFunction<int()> heapFunction([values] { return values[41]; });

    inlineFunction.swap(heapFunction);

    ASSERT_TRUE(inlineFunction);
    ASSERT_TRUE(heapFunction);
    EXPECT_EQ(inlineFunction(), 94);
    EXPECT_EQ(heapFunction(), 12);
}

TEST(ArtifactFunctionContractTest, SwapWithEmptyFunctionTransfersCallable)
{
    ArtifactFunction<int()> function([value = 52] { return value; });
    ArtifactFunction<int()> empty;

    function.swap(empty);

    EXPECT_FALSE(function);
    ASSERT_TRUE(empty);
    EXPECT_EQ(empty(), 52);
}

TEST(ArtifactFunctionContractTest, SelfSwapPreservesHeapCallableAndCaptureLifetime)
{
    auto target = std::make_shared<int>(97);
    std::weak_ptr<int> observed = target;
    std::array<int, 64> padding{};
    ArtifactFunction<int()> function(
        [owned = std::move(target), padding] { return *owned + padding[0]; });

    function.swap(function);

    ASSERT_TRUE(function);
    EXPECT_FALSE(observed.expired());
    EXPECT_EQ(function(), 97);
    function = ArtifactFunction<int()>();
    EXPECT_TRUE(observed.expired());
}

TEST(ArtifactFunctionContractTest, NullptrConstructionIsEmpty)
{
    ArtifactFunction<int()> function(nullptr);
    EXPECT_FALSE(function);
    EXPECT_FALSE(static_cast<bool>(function));
}

TEST(ArtifactFunctionContractTest, NullptrAssignmentClearsCallable)
{
    int destroyCount = 0;
    ArtifactFunction<int()> function{CountedCallable(destroyCount)};
    ASSERT_TRUE(function);

    function = nullptr;

    EXPECT_FALSE(function);
    EXPECT_EQ(destroyCount, 1);

    function = [value = 5] { return value; };
    ASSERT_TRUE(function);
    EXPECT_EQ(function(), 5);
}

TEST(ArtifactFunctionContractTest, CallableAssignmentReplacesTarget)
{
    ArtifactFunction<int()> function;

    function = [value = 11] { return value; };
    ASSERT_TRUE(function);
    EXPECT_EQ(function(), 11);

    function = [value = 22] { return value; };
    EXPECT_EQ(function(), 22);
}

TEST(ArtifactFunctionContractTest, CallableAssignmentFromLvalueCopiesCallable)
{
    auto callable = [value = 33] { return value; };
    ArtifactFunction<int()> function;

    function = callable;

    ASSERT_TRUE(function);
    EXPECT_EQ(function(), 33);
}

TEST(ArtifactFunctionContractTest, ConstFunctionInvokesCallable)
{
    const ArtifactFunction<int()> function([value = 44] { return value; });

    EXPECT_TRUE(function);
    EXPECT_EQ(function(), 44);
}

TEST(ArtifactFunctionContractTest, ConstFunctionInvokesMutableCallableStatefully)
{
    const ArtifactFunction<int()> function([value = 0]() mutable { return ++value; });

    EXPECT_EQ(function(), 1);
    EXPECT_EQ(function(), 2);
}
