using FileCompressor.Compression;

namespace FileCompressor.Benchmarks;

public static class SizeReport
{
    public static void Print()
    {
        Console.WriteLine($"{"data",-7} {"algorithm",-7} {"quality",7} {"single",10} {"blocks",10} {"parallel",10}");

        foreach (var data in new[] { "text", "random" })
        {
            var input = TestData.Create(data);
            foreach (var algorithm in TestData.Algorithms)
            {
                foreach (var quality in new[] { 0, 5, 11 })
                {
                    var sizes = Enum.GetValues<ProcessingMode>()
                        .Select(mode => TestData.Compressor(algorithm, mode).Compress(input, quality).Length * 100.0 / input.Length);
                    Console.WriteLine($"{data,-7} {algorithm,-7} {quality,7} " + string.Join(" ", sizes.Select(s => $"{s,9:F2}%")));
                }
            }
        }
    }
}
