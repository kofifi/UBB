namespace FileCompressor.Compression.Blocks;

public static class BlockFormat
{
    public const int BlockSize = 128 * 1024;
    public const int HeaderSize = 8;
    public const int EntrySize = 8;
    public const int MaxOutputSize = 256 * 1024 * 1024;

    public static ReadOnlySpan<byte> Magic => "BLK1"u8;

    public static bool IsContainer(ReadOnlySpan<byte> data) =>
        data.Length >= HeaderSize && data.StartsWith(Magic);

    public static int BlockCount(int size) => (size + BlockSize - 1) / BlockSize;

    public static CompressionException Invalid() => new("not a valid block file");
}
