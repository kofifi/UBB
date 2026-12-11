using System.Text;
using FileCompressor.Compression;
using FileCompressor.Compression.Blocks;
using FileCompressor.Compression.Brotli;
using FileCompressor.Compression.Lz;
using FileCompressor.Compression.Lz.Matching;
using FileCompressor.Compression.Lzh;

namespace FileCompressor.Benchmarks;

public static class TestData
{
    public const int Size = 1024 * 1024;

    public static byte[] Create(string kind)
    {
        var random = new Random(42);

        if (kind == "random")
        {
            var bytes = new byte[Size];
            random.NextBytes(bytes);
            return bytes;
        }

        var words = new string[3000];
        for (int i = 0; i < words.Length; i++)
        {
            var letters = new char[random.Next(2, 10)];
            for (int j = 0; j < letters.Length; j++)
                letters[j] = (char)('a' + random.Next(10));
            words[i] = new string(letters);
        }

        var text = new StringBuilder(Size + 16);
        while (text.Length < Size)
            text.Append(words[random.Next(words.Length)]).Append(' ');

        return Encoding.ASCII.GetBytes(text.ToString(0, Size));
    }

    public static readonly string[] Algorithms = { "lz", "lzh", "brotli" };

    public static ICompressor Compressor(string algorithm) => algorithm switch
    {
        "lz" => new LzCompressor(Parser()),
        "lzh" => new LzhCompressor(new LzhEncoder(Parser()), new LzhDecoder()),
        _ => new BrotliCompressor(),
    };

    public static ICompressor Compressor(string algorithm, ProcessingMode mode) => mode switch
    {
        ProcessingMode.Blocks => new BlockCompressor(Compressor(algorithm), new SequentialBlockRunner()),
        ProcessingMode.Parallel => new BlockCompressor(Compressor(algorithm), new ParallelBlockRunner()),
        _ => Compressor(algorithm),
    };

    private static LzParser Parser() => new(new SimdMatchLengthCounter());
}
