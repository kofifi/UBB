namespace FileCompressor.Compression.Lzh.Huffman;

public class HuffmanCode
{
    private HuffmanCode(byte[] lengths, uint[] codes)
    {
        Lengths = lengths;
        Codes = codes;
    }

    public byte[] Lengths { get; }

    public uint[] Codes { get; }

    public static HuffmanCode FromFrequencies(int[] frequencies, int maxLength)
    {
        var lengths = HuffmanLengths.Build(frequencies, maxLength);
        return new HuffmanCode(lengths, CanonicalCodes.Build(lengths));
    }
}
