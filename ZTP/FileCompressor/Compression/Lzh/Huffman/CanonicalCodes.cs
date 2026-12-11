namespace FileCompressor.Compression.Lzh.Huffman;

public static class CanonicalCodes
{
    public static uint[] Build(ReadOnlySpan<byte> lengths)
    {
        Span<int> lengthCount = stackalloc int[LzhFormat.MaxCodeLength + 1];
        foreach (byte length in lengths)
        {
            if (length > LzhFormat.MaxCodeLength)
                throw LzhFormat.Invalid();

            lengthCount[length]++;
        }

        lengthCount[0] = 0;
        Span<uint> nextCode = stackalloc uint[LzhFormat.MaxCodeLength + 2];
        uint code = 0;
        for (int length = 1; length <= LzhFormat.MaxCodeLength; length++)
        {
            code = (code + (uint)lengthCount[length - 1]) << 1;
            nextCode[length] = code;
        }

        var codes = new uint[lengths.Length];
        for (int symbol = 0; symbol < lengths.Length; symbol++)
        {
            int length = lengths[symbol];
            if (length == 0)
                continue;

            uint value = nextCode[length]++;
            if (value >= 1u << length)
                throw LzhFormat.Invalid();

            codes[symbol] = Reverse(value, length);
        }

        return codes;
    }

    private static uint Reverse(uint value, int length)
    {
        uint result = 0;
        for (int i = 0; i < length; i++)
        {
            result = result << 1 | (value & 1);
            value >>= 1;
        }

        return result;
    }
}
