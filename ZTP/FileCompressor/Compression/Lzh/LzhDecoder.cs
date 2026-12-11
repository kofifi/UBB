using FileCompressor.Compression.Lz;
using FileCompressor.Compression.Lzh.Bits;
using FileCompressor.Compression.Lzh.Huffman;

namespace FileCompressor.Compression.Lzh;

public class LzhDecoder
{
    public void Decode(ReadOnlySpan<byte> source, Span<byte> target)
    {
        var reader = new BitReader(source);
        var literalLengths = new HuffmanDecoder(ReadLengths(ref reader, LzhFormat.LiteralLengthSymbols));
        var distances = new HuffmanDecoder(ReadLengths(ref reader, LzhFormat.DistanceSymbols));

        int written = 0;
        while (true)
        {
            int symbol = literalLengths.Decode(ref reader);

            if (symbol < LzhFormat.EndOfStream)
            {
                if (written >= target.Length)
                    throw LzhFormat.Invalid();

                target[written++] = (byte)symbol;
                continue;
            }

            if (symbol == LzhFormat.EndOfStream)
                break;

            int lengthSymbol = symbol - LzhFormat.FirstLengthSymbol;
            int length = ValueCode.Value(lengthSymbol, reader.Read(lengthSymbol)) + LzFormat.MinMatch;
            int distanceSymbol = distances.Decode(ref reader);
            int offset = ValueCode.Value(distanceSymbol, reader.Read(distanceSymbol)) + 1;

            if (offset > written || length > target.Length - written)
                throw LzhFormat.Invalid();

            if (offset >= length)
            {
                target.Slice(written - offset, length).CopyTo(target.Slice(written));
            }
            else
            {
                for (int i = 0; i < length; i++)
                    target[written + i] = target[written - offset + i];
            }

            written += length;
        }

        long usedBytes = (reader.BitsConsumed + 7) / 8;
        if (written != target.Length || usedBytes != source.Length)
            throw LzhFormat.Invalid();
    }

    private static byte[] ReadLengths(ref BitReader reader, int count)
    {
        var lengths = new byte[count];
        for (int i = 0; i < count; i++)
            lengths[i] = (byte)reader.Read(LzhFormat.CodeLengthBits);

        return lengths;
    }
}
