using System.Buffers.Binary;
using FileCompressor.Compression.Integrity;
using FileCompressor.Compression.Lzh.Bits;

namespace FileCompressor.Compression.Lzh;

public class LzhCompressor : ICompressor
{
    private readonly LzhEncoder encoder;
    private readonly LzhDecoder decoder;

    public LzhCompressor(LzhEncoder encoder, LzhDecoder decoder)
    {
        this.encoder = encoder;
        this.decoder = decoder;
    }

    public string Name => "lzh";

    public byte[] Compress(byte[] data, int quality)
    {
        if (quality < 0 || quality > 11)
            throw new CompressionException("quality must be between 0 and 11");

        if (data.Length > LzhFormat.MaxOutputSize)
            throw new CompressionException("file is too large");

        using var writer = new BitWriter(data.Length + 1024);
        encoder.Encode(data, quality, writer);

        var output = new byte[LzhFormat.HeaderSize + writer.Written.Length];
        LzhFormat.Magic.CopyTo(output);
        BinaryPrimitives.WriteInt32LittleEndian(output.AsSpan(4), data.Length);
        BinaryPrimitives.WriteUInt32LittleEndian(output.AsSpan(8), Crc32C.Compute(data));
        writer.Written.CopyTo(output.AsSpan(LzhFormat.HeaderSize));
        return output;
    }

    public byte[] Decompress(byte[] data)
    {
        if (data.Length < LzhFormat.HeaderSize || !data.AsSpan().StartsWith(LzhFormat.Magic))
            throw LzhFormat.Invalid();

        int size = BinaryPrimitives.ReadInt32LittleEndian(data.AsSpan(4));
        if (size < 0 || size > LzhFormat.MaxOutputSize)
            throw LzhFormat.Invalid();

        var result = new byte[size];
        decoder.Decode(data.AsSpan(LzhFormat.HeaderSize), result);

        if (Crc32C.Compute(result) != BinaryPrimitives.ReadUInt32LittleEndian(data.AsSpan(8)))
            throw LzhFormat.Invalid();

        return result;
    }
}
