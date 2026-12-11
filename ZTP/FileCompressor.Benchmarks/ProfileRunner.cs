using System.Diagnostics;
using System.Runtime.Intrinsics;
using System.Runtime.Intrinsics.X86;
using FileCompressor.Compression;

namespace FileCompressor.Benchmarks;

public static class ProfileRunner
{
    public static void Run(string[] args)
    {
        if (args.Length > 1 && args[1] == "--list")
        {
            ProfileScenarios.Print();
            return;
        }

        var options = ReadOptions(args);
        if (options.TryGetValue("scenario", out var scenario))
        {
            if (!ProfileScenarios.All.TryGetValue(scenario, out var preset))
                throw new ArgumentException("unknown scenario: " + scenario);

            var presetOptions = ReadOptions(["profile", .. preset.Arguments.Split(' ')]);
            foreach (var (key, value) in options)
                presetOptions[key] = value;

            options = presetOptions;
        }

        string algorithm = options.GetValueOrDefault("algorithm", "lz");
        string counter = options.GetValueOrDefault("counter", "simd");
        string data = options.TryGetValue("file", out var file) ? "file:" + file : options.GetValueOrDefault("data", "text");
        string operation = options.GetValueOrDefault("operation", "compress");
        int quality = int.Parse(options.GetValueOrDefault("quality", "11"));
        double seconds = double.Parse(options.GetValueOrDefault("seconds", "10"), System.Globalization.CultureInfo.InvariantCulture);
        var mode = Enum.Parse<ProcessingMode>(options.GetValueOrDefault("mode", "single"), true);

        var compressor = TestData.Compressor(algorithm, mode, counter);
        var input = TestData.Create(data);
        var compressed = compressor.Compress(input, quality);

        if (!compressor.Decompress(compressed).AsSpan().SequenceEqual(input))
            throw new InvalidOperationException("round trip failed");

        Func<byte[]> work = operation == "decompress"
            ? () => compressor.Decompress(compressed)
            : () => compressor.Compress(input, quality);

        Console.WriteLine((scenario == null ? "" : scenario.ToUpperInvariant() + ": ") + $"algorithm={algorithm} counter={counter} mode={mode} operation={operation} quality={quality} data={data}");
        Console.WriteLine($"cores={Environment.ProcessorCount} vector256={Vector256.IsHardwareAccelerated} sse42={Sse42.IsSupported}");
        Console.WriteLine($"input={input.Length:N0} B, compressed={compressed.Length:N0} B ({compressed.Length * 100.0 / input.Length:F2}%)");

        work();
        int operations = 0;
        long allocatedBefore = GC.GetTotalAllocatedBytes(true);
        var collectionsBefore = Enumerable.Range(0, 3).Select(GC.CollectionCount).ToArray();
        var clock = Stopwatch.StartNew();
        while (operations == 0 || clock.Elapsed.TotalSeconds < seconds)
        {
            work();
            operations++;
        }

        clock.Stop();
        double milliseconds = clock.Elapsed.TotalMilliseconds / operations;
        Console.WriteLine($"operations={operations}, mean={milliseconds:F2} ms, throughput={input.Length / 1048576.0 / (milliseconds / 1000):F1} MB/s");
        long allocated = (GC.GetTotalAllocatedBytes(true) - allocatedBefore) / operations;
        var collections = Enumerable.Range(0, 3).Select(g => GC.CollectionCount(g) - collectionsBefore[g]).ToArray();
        Console.WriteLine($"allocated={allocated / 1024.0:F1} KB/op, gc0={collections[0]}, gc1={collections[1]}, gc2={collections[2]}");
    }

    private static Dictionary<string, string> ReadOptions(string[] args)
    {
        var options = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        for (int i = 1; i + 1 < args.Length; i += 2)
        {
            if (!args[i].StartsWith("--"))
                throw new ArgumentException("expected --option value, got: " + args[i]);

            options[args[i][2..]] = args[i + 1];
        }

        return options;
    }
}
