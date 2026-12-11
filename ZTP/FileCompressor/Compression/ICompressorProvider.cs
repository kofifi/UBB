namespace FileCompressor.Compression;

public interface ICompressorProvider
{
    ICompressor GetCompressor(string name, ProcessingMode mode);

    ICompressor GetDecompressor(string name, ProcessingMode mode, ReadOnlySpan<byte> data);
}
