using FileCompressor.Compression.Blocks;

namespace FileCompressor.Compression;

public class CompressorProvider : ICompressorProvider
{
    private readonly Dictionary<string, ICompressor> codecs;
    private readonly Dictionary<string, ICompressor> sequentialBlocks;
    private readonly Dictionary<string, ICompressor> parallelBlocks;

    public CompressorProvider(
        IEnumerable<ICompressor> codecs,
        [FromKeyedServices(ProcessingMode.Blocks)] IBlockRunner sequential,
        [FromKeyedServices(ProcessingMode.Parallel)] IBlockRunner parallel)
    {
        this.codecs = codecs.ToDictionary(c => c.Name, StringComparer.OrdinalIgnoreCase);
        sequentialBlocks = Wrap(sequential);
        parallelBlocks = Wrap(parallel);
    }

    public ICompressor GetCompressor(string name, ProcessingMode mode) => mode switch
    {
        ProcessingMode.Blocks => Find(sequentialBlocks, name),
        ProcessingMode.Parallel => Find(parallelBlocks, name),
        _ => Find(codecs, name),
    };

    public ICompressor GetDecompressor(string name, ProcessingMode mode, ReadOnlySpan<byte> data)
    {
        if (!BlockFormat.IsContainer(data))
            return Find(codecs, name);

        return mode == ProcessingMode.Parallel ? Find(parallelBlocks, name) : Find(sequentialBlocks, name);
    }

    private Dictionary<string, ICompressor> Wrap(IBlockRunner runner) =>
        codecs.Values.ToDictionary(c => c.Name, c => (ICompressor)new BlockCompressor(c, runner), StringComparer.OrdinalIgnoreCase);

    private static ICompressor Find(Dictionary<string, ICompressor> compressors, string name)
    {
        if (!compressors.TryGetValue(name, out var compressor))
            throw new CompressionException("unknown algorithm: " + name);

        return compressor;
    }
}
