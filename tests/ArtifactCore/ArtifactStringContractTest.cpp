#include <gtest/gtest.h>

#include <array>
#include <cstddef>
#include <limits>
#include <random>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

import Core.ArtifactArray;
import Core.ArtifactString;

using namespace ArtifactCore;

namespace {

std::vector<std::string> toStrings(const Array<String>& values)
{
    std::vector<std::string> result;
    for (const String& value : values) result.push_back(toStdString(value));
    return result;
}

} // namespace

TEST(ArtifactStringContractTest, DefaultNullAndCharacterConstruction)
{
    const String empty;
    const String fromNull(static_cast<const char*>(nullptr));
    const String one('x');
    EXPECT_TRUE(empty.isEmpty());
    EXPECT_TRUE(fromNull.isEmpty());
    EXPECT_EQ(empty.capacity(), String::kSmallCapacity);
    EXPECT_EQ(one.length(), 1u);
    EXPECT_EQ(one.at(0), 'x');
    EXPECT_EQ(one.at(1), '\0');
}

TEST(ArtifactStringContractTest, SmallBufferBoundaryKeepsInlineCapacityUntilExceeded)
{
    const String inlineString(std::string(String::kSmallCapacity, 'a'));
    const String heapString(std::string(String::kSmallCapacity + 1, 'b'));
    EXPECT_EQ(inlineString.length(), String::kSmallCapacity);
    EXPECT_EQ(inlineString.capacity(), String::kSmallCapacity);
    EXPECT_GT(heapString.capacity(), String::kSmallCapacity);
    EXPECT_EQ(heapString.length(), String::kSmallCapacity + 1);
}

TEST(ArtifactStringContractTest, ReservePreservesContentsAndNeverShrinksCapacity)
{
    String value("reserved");
    const std::size_t inlineCapacity = value.capacity();

    value.reserve(inlineCapacity + 1);
    const std::size_t expandedCapacity = value.capacity();
    EXPECT_GE(expandedCapacity, inlineCapacity + 1);
    EXPECT_EQ(value, "reserved");
    EXPECT_EQ(value.data()[value.length()], '\0');

    value.reserve(1);
    EXPECT_EQ(value.capacity(), expandedCapacity);
    EXPECT_EQ(value, "reserved");
    EXPECT_EQ(value.data()[value.length()], '\0');
}

TEST(ArtifactStringContractTest, CopyAndMovePreserveContentsAcrossStorageModes)
{
    String small("short");
    String smallCopy(small);
    String smallMoved(std::move(smallCopy));
    EXPECT_EQ(smallMoved, "short");
    EXPECT_TRUE(smallCopy.isEmpty());

    String large(std::string(64, 'L'));
    String largeCopy(large);
    String destination("old");
    destination = std::move(largeCopy);
    EXPECT_EQ(destination.length(), 64u);
    EXPECT_EQ(largeCopy.length(), 0u);
    EXPECT_EQ(large.length(), 64u);
}

TEST(ArtifactStringContractTest, AppendSupportsSelfAndInteriorAliasesAcrossGrowth)
{
    String small("short");
    small.append(small.data(), small.length());
    EXPECT_EQ(small, "shortshort");

    String large(std::string(20, 'x'));
    large.append(large.data(), large.length());
    EXPECT_EQ(large.length(), 40u);
    EXPECT_EQ(large.substr(0, 20), String("xxxxxxxxxxxxxxxxxxxx"));
    EXPECT_EQ(large.substr(20, 20), String("xxxxxxxxxxxxxxxxxxxx"));

    String interior("abcdef");
    interior.append(interior.data() + 1, 3);
    EXPECT_EQ(interior, "abcdefbcd");
}

TEST(ArtifactStringContractTest, AppendOverloadsAndClearMaintainValidTerminator)
{
    String value("a");
    value += "b";
    value += std::string("c");
    value += std::string_view("d");
    value += StringView("ef");
    value += 'g';
    EXPECT_EQ(value, "abcdefg");
    EXPECT_EQ(value.data()[value.length()], '\0');
    value.clear();
    EXPECT_TRUE(value.isEmpty());
    EXPECT_EQ(value.data()[0], '\0');
}

TEST(ArtifactStringContractTest, AppendNullPointerIsNoOpAndPreservesTerminator)
{
    String value("payload");

    value.append(nullptr, 4);

    EXPECT_EQ(value, "payload");
    EXPECT_EQ(value.data()[value.length()], '\0');
}

TEST(ArtifactStringContractTest, ExplicitLengthConstructionAndAppendPreserveEmbeddedNull)
{
    constexpr char bytes[] = {'a', '\0', 'b'};
    String value(bytes, sizeof(bytes));
    value.append("!", 1);
    EXPECT_EQ(value.length(), 4u);
    EXPECT_EQ(value.at(0), 'a');
    EXPECT_EQ(value.at(1), '\0');
    EXPECT_EQ(value.at(2), 'b');
    EXPECT_EQ(value.at(3), '!');
    EXPECT_EQ(toStdString(value), std::string("a\0b!", 4));
    EXPECT_TRUE(value.contains('\0'));
    EXPECT_EQ(String(value), value);
}

TEST(ArtifactStringContractTest, ExplicitLengthSearchFindsPatternsAcrossEmbeddedNullBytes)
{
    const String value(std::string_view("a\0b\0a", 5));
    constexpr std::string_view nullAndB("\0b", 2);

    EXPECT_EQ(value.indexOf(nullAndB), 1);
    EXPECT_EQ(value.indexOf(nullAndB, 2), -1);
    EXPECT_TRUE(value.contains(nullAndB));
    EXPECT_EQ(value.count('\0'), 2);
    EXPECT_EQ(value.lastIndexOf('\0'), 3);
}

TEST(ArtifactStringContractTest, MidLeftRightAndSubstrClampAtBounds)
{
    const String value("abcdef");
    EXPECT_EQ(value.substr(2, 3), "cde");
    EXPECT_EQ(value.substr(4, 99), "ef");
    EXPECT_TRUE(value.substr(value.length()).isEmpty());
    EXPECT_EQ(toStdString(value.mid(1, 2)), "bc");
    EXPECT_EQ(toStdString(value.left(3)), "abc");
    EXPECT_EQ(toStdString(value.right(2)), "ef");
    EXPECT_EQ(toStdString(value.right(99)), "abcdef");
    EXPECT_TRUE(value.left(0).isEmpty());
}

TEST(ArtifactStringContractTest, MultibyteUtf8OperationsUseByteOffsets)
{
    constexpr std::string_view firstCharacter("\xE6\x9D\xB1", 3);
    constexpr std::string_view secondCharacter("\xE4\xBA\xAC", 3);
    const String value(std::string_view("\xE6\x9D\xB1\xE4\xBA\xAC", 6));

    EXPECT_EQ(value.length(), 6u);
    EXPECT_EQ(value.indexOf(secondCharacter), 3);
    EXPECT_EQ(toStdString(value.substr(0, 3)), std::string(firstCharacter));
    EXPECT_EQ(toStdString(value.substr(3, 3)), std::string(secondCharacter));
    EXPECT_EQ(toStdString(value),
              std::string(firstCharacter) + std::string(secondCharacter));
}

TEST(ArtifactStringContractTest, SearchHonorsStartOffsetAndMissingResults)
{
    const String value("ababa");
    EXPECT_EQ(value.indexOf('a'), 0);
    EXPECT_EQ(value.indexOf('a', 1), 2);
    EXPECT_EQ(value.indexOf("ba"), 1);
    EXPECT_EQ(value.indexOf(std::string_view("ba"), 2), 3);
    EXPECT_EQ(value.lastIndexOf('a'), 4);
    EXPECT_EQ(value.find('z'), static_cast<size_t>(-1));
    EXPECT_EQ(value.find("missing"), static_cast<size_t>(-1));
    EXPECT_TRUE(value.contains("aba"));
    EXPECT_EQ(value.count('a'), 3);
}

TEST(ArtifactStringContractTest, PrefixSuffixAndOrderingUseBytewiseContents)
{
    const String value("artifact");
    EXPECT_TRUE(value.startsWith("art"));
    EXPECT_TRUE(value.endsWith(std::string_view("fact")));
    EXPECT_FALSE(value.startsWith("fact"));
    EXPECT_FALSE(value.endsWith("art"));
    EXPECT_LT(String("alpha"), String("beta"));
    EXPECT_NE(String("same"), String("different"));
}

TEST(ArtifactStringContractTest, ReplaceClampsRemovedLengthAndIgnoresOutOfRangePosition)
{
    String value("abcdef");
    value.replace(2, 2, "XY");
    EXPECT_EQ(value, "abXYef");
    value.replace(4, 99, std::string_view("!"));
    EXPECT_EQ(value, "abXY!");
    value.replace(99, 1, "ignored");
    EXPECT_EQ(value, "abXY!");
    value.replace(0, 2, std::string(""));
    EXPECT_EQ(value, "XY!");
}

TEST(ArtifactStringContractTest, ReplaceWithZeroCountInsertsAtBeginningMiddleAndEnd)
{
    String value("abcd");

    value.replace(0, 0, "^");
    value.replace(3, 0, "-");
    value.replace(value.length(), 0, "$");

    EXPECT_EQ(value, "^ab-cd$");
    EXPECT_EQ(value.length(), 8u);
    EXPECT_EQ(value.data()[value.length()], '\0');
}

TEST(ArtifactStringContractTest, NullReplacementPointerDeletesSelectedRange)
{
    String value("abcdef");

    value.replace(2, 3, static_cast<const char*>(nullptr));

    EXPECT_EQ(value, "abf");
    EXPECT_EQ(value.data()[value.length()], '\0');
}

TEST(ArtifactStringContractTest, NumericConversionReportsSuccessAndInvalidInput)
{
    bool integerOk = false;
    bool doubleOk = false;
    EXPECT_EQ(String("-42tail").toInt(&integerOk), -42);
    EXPECT_TRUE(integerOk);
    EXPECT_DOUBLE_EQ(String("3.25rest").toDouble(&doubleOk), 3.25);
    EXPECT_TRUE(doubleOk);
    EXPECT_EQ(String("not-number").toInt(&integerOk), 0);
    EXPECT_FALSE(integerOk);
    EXPECT_DOUBLE_EQ(String("invalid").toDouble(&doubleOk), 0.0);
    EXPECT_FALSE(doubleOk);
}

TEST(ArtifactStringContractTest, NumericConversionReportsOutOfRangeInputAsFailure)
{
    bool integerOk = true;
    bool doubleOk = true;

    static_cast<void>(String("999999999999999999999999999999999999999999")
                          .toInt(&integerOk));
    static_cast<void>(String("1e9999").toDouble(&doubleOk));

    EXPECT_FALSE(integerOk);
    EXPECT_FALSE(doubleOk);
}

TEST(ArtifactStringContractTest, NumericConversionOfNullInputReportsFailure)
{
    const String nullInput(static_cast<const char*>(nullptr));
    bool integerOk = true;
    bool doubleOk = true;

    EXPECT_EQ(nullInput.toInt(&integerOk), 0);
    EXPECT_FALSE(integerOk);
    EXPECT_DOUBLE_EQ(nullInput.toDouble(&doubleOk), 0.0);
    EXPECT_FALSE(doubleOk);
}

TEST(ArtifactStringContractTest, NumericConversionAcceptsLeadingWhitespaceAndPlusSign)
{
    bool integerOk = false;
    bool doubleOk = false;

    EXPECT_EQ(String(" \t+42tail").toInt(&integerOk), 42);
    EXPECT_TRUE(integerOk);
    EXPECT_DOUBLE_EQ(String(" \t+3.5e1tail").toDouble(&doubleOk), 35.0);
    EXPECT_TRUE(doubleOk);
}

TEST(ArtifactStringContractTest, NumberFormattingUsesRequestedPrecision)
{
    EXPECT_EQ(String::number(-23), "-23");
    EXPECT_EQ(String::number(1.26, 1), "1.3");
    EXPECT_EQ(String::number(1.25, 3), "1.250");
    EXPECT_EQ(String::number(1.0, -2), "1");
}

TEST(ArtifactStringContractTest, AsciiCaseAndTrimHelpersDoNotDependOnLocale)
{
    EXPECT_EQ(asciiLower(StringView("MiXeD")), String("mixed"));
    EXPECT_EQ(asciiUpper(StringView("MiXeD")), String("MIXED"));
    EXPECT_EQ(asciiTrimmed(StringView(" \tvalue\r\n")), String("value"));
    EXPECT_EQ(asciiTrimmed(StringView("\v\f")), String(""));
    EXPECT_TRUE(asciiIsSpace('\v'));
    EXPECT_FALSE(asciiIsSpace('\0'));
    EXPECT_EQ(asciiLowerChar('A'), 'a');
    EXPECT_EQ(asciiUpperChar('z'), 'Z');
}

TEST(ArtifactStringContractTest, AsciiPrefixSuffixHelpersHandleEmptyAndOversizedInputs)
{
    const StringView value("artifact");
    EXPECT_TRUE(asciiStartsWith(value, StringView("art")));
    EXPECT_TRUE(asciiEndsWith(value, StringView("fact")));
    EXPECT_TRUE(asciiStartsWith(value, StringView("")));
    EXPECT_TRUE(asciiEndsWith(value, StringView("")));
    EXPECT_FALSE(asciiStartsWith(value, StringView("artifacts")));
    EXPECT_FALSE(asciiEndsWith(value, StringView("artifacts")));
}

TEST(ArtifactStringContractTest, AsciiSplitPreservesEmptySegmentsIncludingEmptyInput)
{
    EXPECT_EQ(toStrings(asciiSplit(StringView("a,,b,"), ',')),
              (std::vector<std::string>{"a", "", "b", ""}));
    EXPECT_EQ(toStrings(asciiSplit(StringView(""), ',')),
              (std::vector<std::string>{""}));
}

TEST(ArtifactStringContractTest, AsciiHelpersAcceptDefaultConstructedEmptyView)
{
    const StringView empty;

    EXPECT_TRUE(asciiLower(empty).isEmpty());
    EXPECT_TRUE(asciiUpper(empty).isEmpty());
    EXPECT_TRUE(asciiTrimmed(empty).isEmpty());

    const auto fields = asciiSplit(empty, ',');
    ASSERT_EQ(fields.size(), 1u);
    EXPECT_TRUE(fields[0].isEmpty());
    EXPECT_TRUE(asciiJoin(fields, StringView("/")).isEmpty());
}

TEST(ArtifactStringContractTest, AsciiJoinUsesSeparatorBetweenPartsOnly)
{
    Array<String> parts{"a", "", "b"};
    EXPECT_EQ(asciiJoin(parts, StringView("::")), "a::::b");
    EXPECT_EQ(asciiJoin(Array<String>{}, StringView("::")), "");
    EXPECT_EQ(asciiJoin(Array<String>{"only"}, StringView("::")), "only");
}

TEST(ArtifactStringContractTest, AsciiSplitJoinRoundTripsShortDelimiterAndNulPatterns)
{
    constexpr std::array<char, 3> alphabet{'a', ',', '\0'};
    constexpr std::array<char, 2> separators{',', '\0'};
    std::size_t combinations = 1;

    for (std::size_t length = 0; length <= 6; ++length) {
        for (std::size_t encoded = 0; encoded < combinations; ++encoded) {
            std::string source(length, '\0');
            std::size_t remaining = encoded;
            for (char& character : source) {
                character = alphabet[remaining % alphabet.size()];
                remaining /= alphabet.size();
            }

            for (const char separator : separators) {
                const auto fields = asciiSplit(
                    StringView(source.data(), source.size()), separator);
                const StringView separatorView(&separator, 1);
                SCOPED_TRACE(::testing::Message()
                    << "length=" << length << " encoded=" << encoded
                    << " separator=" << static_cast<int>(separator));
                EXPECT_EQ(toStdString(asciiJoin(fields, separatorView)), source);
            }
        }
        combinations *= alphabet.size();
    }
}

TEST(ArtifactStringContractTest, StringViewExplicitLengthPreservesNullBytes)
{
    constexpr char bytes[] = {'a', '\0', 'b'};
    const StringView view(bytes, sizeof(bytes));
    EXPECT_EQ(view.length(), 3u);
    EXPECT_EQ(view.at(0), 'a');
    EXPECT_EQ(view.at(1), '\0');
    EXPECT_EQ(view.at(2), 'b');
    EXPECT_EQ(view.at(3), '\0');
    EXPECT_EQ(view, StringView(bytes, sizeof(bytes)));
    EXPECT_NE(view, StringView("a"));
}

TEST(ArtifactStringContractTest, StringViewIterationCoversExplicitLengthIncludingNullBytes)
{
    constexpr char bytes[] = {'a', '\0', 'b'};
    const StringView view(bytes, sizeof(bytes));

    EXPECT_EQ(view.begin(), bytes);
    EXPECT_EQ(view.end() - view.begin(), 3);
    EXPECT_EQ(std::string(view.begin(), view.end()), std::string(bytes, sizeof(bytes)));
}

TEST(ArtifactStringContractTest, AssignmentAndSelfAssignmentPreserveStorageInvariants)
{
    String value(std::string(64, 'x'));
    value = String("small");
    EXPECT_EQ(value, "small");
    EXPECT_EQ(value.capacity(), String::kSmallCapacity);

    value = std::string_view("a longer replacement");
    EXPECT_EQ(value, "a longer replacement");
    value = value;
    EXPECT_EQ(value, "a longer replacement");
    value = std::move(value);
    EXPECT_EQ(value, "a longer replacement");
}

TEST(ArtifactStringContractTest, ReplaceCanReadReplacementBytesFromSameString)
{
    String value("abcdef");
    value.replace(1, 2, std::string_view(value.data() + 3, 2));
    EXPECT_EQ(value, "adedef");
}

TEST(ArtifactStringContractTest, ReplaceCanGrowFromAnAliasedInteriorView)
{
    String value("abcd");
    const std::string_view replacement(value.data() + 1, 3);

    value.replace(1, 1, replacement);

    EXPECT_EQ(value, "abcdcd");
    EXPECT_EQ(value.length(), 6u);
    EXPECT_EQ(value.data()[value.length()], '\0');
}

TEST(ArtifactStringContractTest, AppendStringViewCanAliasAcrossInlineGrowth)
{
    String value("0123456789abcdef");
    value.append(StringView(value.data(), value.length()));
    EXPECT_EQ(value, "0123456789abcdef0123456789abcdef");
    EXPECT_EQ(value.data()[value.length()], '\0');
}

TEST(ArtifactStringContractTest, EmptyAndZeroLengthViewsHaveConsistentBounds)
{
    const String empty;
    EXPECT_TRUE(empty.mid(0).isEmpty());
    EXPECT_TRUE(empty.left(5).isEmpty());
    EXPECT_TRUE(empty.right(5).isEmpty());
    const String value("abc");
    EXPECT_TRUE(value.right(0).isEmpty());
    EXPECT_EQ(toStdString(value.right(0)), "");
}

TEST(ArtifactStringContractTest, AsciiCaseHelpersLeaveHighBitBytesUnchanged)
{
    constexpr char bytes[] = {static_cast<char>(0xC3), static_cast<char>(0x89), 'A'};
    constexpr char lowerExpected[] = {static_cast<char>(0xC3), static_cast<char>(0x89), 'a'};
    constexpr char upperExpected[] = {static_cast<char>(0xC3), static_cast<char>(0x89), 'A'};
    EXPECT_EQ(asciiLower(StringView(bytes, sizeof(bytes))),
              String(lowerExpected, sizeof(lowerExpected)));
    EXPECT_EQ(asciiUpper(StringView(bytes, sizeof(bytes))),
              String(upperExpected, sizeof(upperExpected)));
}

TEST(ArtifactStringContractTest, AsciiTrimPreservesUtf8NonBreakingSpaces)
{
    const char text[] = {
        static_cast<char>(0xC2), static_cast<char>(0xA0), 'x',
        static_cast<char>(0xC2), static_cast<char>(0xA0)};

    const String trimmed = asciiTrimmed(StringView(text, sizeof(text)));

    ASSERT_EQ(trimmed.length(), sizeof(text));
    for (std::size_t index = 0; index < sizeof(text); ++index) {
        EXPECT_EQ(trimmed.at(index), text[index]);
    }
}


TEST(ArtifactStringContractTest, SearchOffsetsAtAndBeyondEndReturnNotFound)
{
    const String value("ababa");
    constexpr int notFound = -1;
    const size_t sizeNotFound = static_cast<size_t>(-1);

    EXPECT_EQ(value.indexOf('a', value.length()), notFound);
    EXPECT_EQ(value.indexOf('a', value.length() + 1), notFound);
    EXPECT_EQ(value.indexOf("ba", value.length()), notFound);
    EXPECT_EQ(value.indexOf(std::string_view("ba"), value.length() + 1), notFound);
    EXPECT_EQ(value.find('a', value.length()), sizeNotFound);
    EXPECT_EQ(value.find(std::string_view("a"), value.length() + 100), sizeNotFound);
}

TEST(ArtifactStringContractTest, MovedFromStringsRemainReusableAcrossStorageModes)
{
    String smallSource("short");
    String smallDestination(std::move(smallSource));
    EXPECT_TRUE(smallSource.isEmpty());
    EXPECT_EQ(smallSource.data()[0], '\0');
    smallSource.append(StringView("again"));
    EXPECT_EQ(smallSource, "again");
    EXPECT_EQ(smallSource.data()[smallSource.length()], '\0');

    String largeSource(std::string(64, 'L'));
    String largeDestination(std::move(largeSource));
    EXPECT_EQ(largeDestination.length(), 64u);
    EXPECT_TRUE(largeSource.isEmpty());
    EXPECT_EQ(largeSource.capacity(), String::kSmallCapacity);
    EXPECT_EQ(largeSource.data()[0], '\0');
    largeSource.append(StringView("reused"));
    EXPECT_EQ(largeSource, "reused");
    EXPECT_EQ(largeSource.data()[largeSource.length()], '\0');
}

TEST(ArtifactStringContractTest, NumericConversionRejectsWhitespaceAndSignOnlyInputs)
{
    bool integerOk = true;
    bool doubleOk = true;

    EXPECT_EQ(String(" \t\r\n").toInt(&integerOk), 0);
    EXPECT_FALSE(integerOk);
    EXPECT_EQ(String("+").toInt(&integerOk), 0);
    EXPECT_FALSE(integerOk);
    EXPECT_DOUBLE_EQ(String(" \t\r\n").toDouble(&doubleOk), 0.0);
    EXPECT_FALSE(doubleOk);
    EXPECT_DOUBLE_EQ(String("-").toDouble(&doubleOk), 0.0);
    EXPECT_FALSE(doubleOk);
}

TEST(ArtifactStringContractTest, PrefixSuffixAndOrderingHandleEmptyAndEqualValues)
{
    const String empty;
    const String value("artifact");
    const String equal("artifact");

    EXPECT_TRUE(empty.startsWith(""));
    EXPECT_TRUE(empty.endsWith(StringView{}));
    EXPECT_TRUE(value.startsWith(StringView{}));
    EXPECT_TRUE(value.endsWith(""));
    EXPECT_TRUE(value.startsWith("artifact"));
    EXPECT_TRUE(value.endsWith("artifact"));
    EXPECT_FALSE(value.startsWith("artifacts"));
    EXPECT_FALSE(value.endsWith("artifactx"));

    EXPECT_FALSE(value < equal);
    EXPECT_FALSE(equal < value);
    EXPECT_LT(String("art"), value);
    EXPECT_FALSE(value < String("art"));
}

TEST(ArtifactStringContractTest, ViewSlicesClampHugeCountsAndPreserveEmbeddedNullBytes)
{
    constexpr char bytes[] = {'a', '\0', 'b'};
    const String value(bytes, sizeof(bytes));
    const std::size_t hugeCount = static_cast<std::size_t>(-1);

    EXPECT_EQ(toStdString(value.mid(1, hugeCount)), std::string("\0b", 2));
    EXPECT_EQ(toStdString(value.mid(2, hugeCount)), std::string("b", 1));
    EXPECT_TRUE(value.mid(value.length(), hugeCount).isEmpty());
    EXPECT_TRUE(value.mid(value.length() + 1, 1).isEmpty());
    EXPECT_EQ(toStdString(value.left(hugeCount)), std::string(bytes, sizeof(bytes)));
    EXPECT_EQ(toStdString(value.right(2)), std::string("\0b", 2));
}

TEST(ArtifactStringContractTest, NumberFormattingUsesDefaultPrecisionAndPreservesNegativeZero)
{
    EXPECT_EQ(String::number(1.2), "1.20");
    EXPECT_EQ(String::number(-0.0), "-0.00");
    EXPECT_EQ(String::number(12.345, 0), "12");
}

TEST(ArtifactStringContractTest, IntegerNumberFormattingCoversZeroAndSignedLimits)
{
    EXPECT_EQ(String::number(0), "0");
    EXPECT_EQ(String::number(std::numeric_limits<int>::min()),
              std::to_string(std::numeric_limits<int>::min()));
    EXPECT_EQ(String::number(std::numeric_limits<int>::max()),
              std::to_string(std::numeric_limits<int>::max()));
}

TEST(ArtifactStringContractTest, CopiesAreIndependentAcrossInlineAndHeapStorage)
{
    String smallOriginal("small");
    String smallCopy(smallOriginal);
    smallCopy.append(StringView(" copy"));
    EXPECT_EQ(smallCopy, "small copy");
    EXPECT_EQ(smallOriginal, "small");

    String largeOriginal(std::string(64, 'L'));
    String largeCopy;
    largeCopy = largeOriginal;
    largeCopy.replace(0, 1, "X");
    EXPECT_EQ(largeCopy.at(0), 'X');
    EXPECT_EQ(largeOriginal.at(0), 'L');
    EXPECT_EQ(largeOriginal.length(), 64u);
}

TEST(ArtifactStringContractTest, PrefixAndSuffixViewsCompareExplicitBytesAcrossNulls)
{
    constexpr char bytes[] = {'a', '\0', 'b'};
    const String value(bytes, sizeof(bytes));
    const StringView prefix(bytes, 2);
    const std::string_view suffix(bytes + 1, 2);

    EXPECT_TRUE(value.startsWith(prefix));
    EXPECT_TRUE(value.endsWith(suffix));
    EXPECT_FALSE(value.startsWith(StringView(bytes + 1, 2)));
    EXPECT_FALSE(value.endsWith(std::string_view(bytes, 2)));
}

TEST(ArtifactStringContractTest, DeterministicMixedMutationsMatchByteStringModel)
{
    String actual;
    std::string expected;
    std::mt19937 generator(0x57A1BEEFu);
    std::uniform_int_distribution<int> operationDistribution(0, 3);
    std::uniform_int_distribution<int> payloadLengthDistribution(0, 24);
    std::uniform_int_distribution<int> byteDistribution(0, 5);

    for (int step = 0; step < 2400; ++step) {
        const int operation = operationDistribution(generator);
        if (operation == 0 || operation == 1) {
            std::string payload;
            const int payloadLength = payloadLengthDistribution(generator);
            payload.reserve(static_cast<std::size_t>(payloadLength));
            for (int index = 0; index < payloadLength; ++index) {
                const int byte = byteDistribution(generator);
                payload.push_back(byte == 0 ? '\0' : static_cast<char>('a' + byte - 1));
            }

            if (operation == 0) {
                actual.append(payload.data(), payload.size());
                expected.append(payload);
            } else {
                std::uniform_int_distribution<std::size_t> positionDistribution(
                    0, expected.size() + 2);
                std::uniform_int_distribution<std::size_t> countDistribution(0, 32);
                const std::size_t position = positionDistribution(generator);
                const std::size_t count = countDistribution(generator);
                actual.replace(position, count, std::string_view(payload.data(), payload.size()));
                if (position <= expected.size()) {
                    expected.replace(position, count, payload);
                }
            }
        } else if (operation == 2) {
            actual.clear();
            expected.clear();
        } else {
            String copy(actual);
            actual = copy;
        }

        EXPECT_EQ(actual.length(), expected.size()) << "step=" << step;
        EXPECT_EQ(toStdString(actual), expected) << "step=" << step;
        ASSERT_NE(actual.data(), nullptr);
        EXPECT_EQ(actual.data()[actual.length()], '\0') << "step=" << step;
    }
}
