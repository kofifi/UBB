using BenchmarkDotNet.Attributes;
using FileCompressor.Compression.Integrity;

namespace FileCompressor.Benchmarks;

[MemoryDiagnoser]
public class ChecksumBenchmarks
{
    private byte[] input;

    [GlobalSetup]
    public void Setup() => input = TestData.Create("random");

    [Benchmark(Baseline = true)]
    public uint Scalar() => Crc32C.ComputeScalar(input);

    [Benchmark]
    public uint Sse42() => Crc32C.Compute(input);
}
