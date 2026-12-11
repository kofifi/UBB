namespace FileCompressor.Benchmarks;

public static class ProfileScenarios
{
    public static readonly IReadOnlyDictionary<string, (string Tool, string Arguments)> All =
        new Dictionary<string, (string, string)>(StringComparer.OrdinalIgnoreCase)
        {
            ["S08"] = ("dotTrace Sampling", "--algorithm lz --counter scalar --data repeat --quality 5 --seconds 15"),
            ["S09"] = ("dotTrace Sampling", "--algorithm lz --counter simd --data repeat --quality 5 --seconds 15"),
            ["S10"] = ("dotTrace Sampling", "--algorithm lz --counter simd --data text --quality 11 --seconds 15"),
            ["S11"] = ("dotTrace Sampling", "--algorithm brotli --data text --quality 11 --seconds 15"),
            ["S12"] = ("dotTrace Sampling", "--algorithm lzh --data text --quality 11 --seconds 15"),
            ["S13"] = ("dotTrace Timeline", "--algorithm brotli --mode blocks --data text --quality 11 --seconds 15"),
            ["S14"] = ("dotTrace Timeline", "--algorithm brotli --mode parallel --data text --quality 11 --seconds 15"),
            ["S15"] = ("dotTrace Timeline", "--algorithm lzh --mode parallel --data text --quality 11 --seconds 15"),
            ["S16"] = ("dotTrace Timeline", "--algorithm lz --mode parallel --data text --quality 5 --seconds 15"),
            ["S17"] = ("dotTrace Timeline", "--algorithm lzh --data text --quality 11 --seconds 15"),
            ["S18"] = ("dotMemory", "--algorithm brotli --data text --quality 5 --seconds 10"),
            ["S19"] = ("dotMemory", "--algorithm lzh --data text --quality 5 --seconds 10"),
            ["S20"] = ("Task Manager", "--algorithm brotli --mode single --data text --quality 11 --seconds 30"),
            ["S21"] = ("Task Manager", "--algorithm brotli --mode parallel --data text --quality 11 --seconds 30"),
        };

    public static void Print()
    {
        foreach (var (id, (tool, arguments)) in All)
            Console.WriteLine($"{id}  {tool,-18} profile {arguments}");
    }
}
