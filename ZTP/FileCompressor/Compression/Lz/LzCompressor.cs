namespace FileCompressor.Compression.Lz;

public class LzCompressor : ICompressor
{
    private readonly ILzParser parser;

    public LzCompressor(ILzParser parser)
    {
        this.parser = parser;
    }

    public string Name => "lz";

    public byte[] Compress(byte[] data, int quality)
    {
        if (quality < 0 || quality > 11)
            throw new CompressionException("quality must be between 0 and 11");

        var writer = new LzBlockWriter(data.Length);
        parser.Parse(data, quality, writer);
        return writer.ToArray();
    }

    public byte[] Decompress(byte[] data) => LzBlockReader.Read(data);
}
