using FileCompressor.Compression.Lzh.Bits;

namespace FileCompressor.Compression.Lzh.Huffman;

public class HuffmanDecoder
{
    private readonly ushort[] table;
    private readonly int tableBits;

    public HuffmanDecoder(ReadOnlySpan<byte> lengths)
    {
        var codes = CanonicalCodes.Build(lengths);

        tableBits = 1;
        foreach (byte length in lengths)
            tableBits = Math.Max(tableBits, length);

        table = new ushort[1 << tableBits];
        for (int symbol = 0; symbol < lengths.Length; symbol++)
        {
            int length = lengths[symbol];
            if (length == 0)
                continue;

            ushort entry = (ushort)(symbol << 4 | length);
            for (int i = (int)codes[symbol]; i < table.Length; i += 1 << length)
                table[i] = entry;
        }
    }

    public int Decode(ref BitReader reader)
    {
        int entry = table[reader.Peek(tableBits)];
        int length = entry & 15;
        if (length == 0)
            throw LzhFormat.Invalid();

        reader.Skip(length);
        return entry >> 4;
    }
}
