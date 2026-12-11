using BenchmarkDotNet.Attributes;
using FileCompressor.Compression;

namespace FileCompressor.Benchmarks;

[MemoryDiagnoser]
[SimpleJob(launchCount: 1, warmupCount: 2, iterationCount: 5)]
public class ProcessingModeBenchmarks
{
    private ICompressor compressor;
    private byte[] input;
    private byte[] compressed;

    [Params("lz", "lzh", "brotli")]
    public string Algorithm;

    [Params(ProcessingMode.Single, ProcessingMode.Blocks, ProcessingMode.Parallel)]
    public ProcessingMode Mode;

    [Params("text", "random")]
    public string Data;

    [Params(5, 11)]
    public int Quality;

    [GlobalSetup]
    public void Setup()
    {
        compressor = TestData.Compressor(Algorithm, Mode);
        input = TestData.Create(Data);
        compressed = compressor.Compress(input, Quality);
    }

    [Benchmark]
    public byte[] Compress() => compressor.Compress(input, Quality);

    [Benchmark]
    public byte[] Decompress() => compressor.Decompress(compressed);
}
