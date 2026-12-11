using FileCompressor.Compression.Lz;
using FileCompressor.Compression.Lzh.Bits;
using FileCompressor.Compression.Lzh.Huffman;

namespace FileCompressor.Compression.Lzh;

public class LzhEncoder
{
    private readonly ILzParser parser;

    public LzhEncoder(ILzParser parser)
    {
        this.parser = parser;
    }

    public void Encode(ArraySegment<byte> block, int quality, BitWriter writer)
    {
        using var collector = new SequenceCollector(block.Count);
        parser.Parse(block, quality, collector);

        var literalLengths = HuffmanCode.FromFrequencies(collector.LiteralLengthFrequencies, LzhFormat.MaxCodeLength);
        var distances = HuffmanCode.FromFrequencies(collector.DistanceFrequencies, LzhFormat.MaxCodeLength);

        WriteLengths(writer, literalLengths.Lengths);
        WriteLengths(writer, distances.Lengths);

        ReadOnlySpan<byte> data = block;

        foreach (var sequence in collector.Sequences)
        {
            foreach (byte literal in data.Slice(sequence.LiteralStart, sequence.LiteralCount))
                WriteSymbol(writer, literalLengths, literal);

            if (sequence.Match.Length == 0)
                break;

            WriteValue(writer, literalLengths, LzhFormat.FirstLengthSymbol, sequence.Match.Length - LzFormat.MinMatch);
            WriteValue(writer, distances, 0, sequence.Match.Offset - 1);
        }

        WriteSymbol(writer, literalLengths, LzhFormat.EndOfStream);
        writer.Finish();
    }

    private static void WriteLengths(BitWriter writer, byte[] lengths)
    {
        foreach (byte length in lengths)
            writer.Write(length, LzhFormat.CodeLengthBits);
    }

    private static void WriteSymbol(BitWriter writer, HuffmanCode code, int symbol) =>
        writer.Write(code.Codes[symbol], code.Lengths[symbol]);

    private static void WriteValue(BitWriter writer, HuffmanCode code, int firstSymbol, int value)
    {
        int symbol = ValueCode.Symbol(value);
        WriteSymbol(writer, code, firstSymbol + symbol);
        writer.Write(ValueCode.Extra(value, symbol), symbol);
    }
}
