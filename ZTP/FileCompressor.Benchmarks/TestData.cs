using System.Globalization;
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

    public static readonly string[] Kinds = { "text", "log", "repeat", "random" };

    public static byte[] Create(string kind)
    {
        if (kind.StartsWith("file:"))
            return File.ReadAllBytes(kind[5..]);

        return kind switch
        {
            "text" => Text(),
            "log" => Log(),
            "repeat" => Repeat(),
            "random" => RandomBytes(),
            _ => throw new ArgumentException("unknown data: " + kind),
        };
    }

    private static byte[] RandomBytes()
    {
        var bytes = new byte[Size];
        new Random(42).NextBytes(bytes);
        return bytes;
    }

    private static byte[] Repeat()
    {
        var random = new Random(42);
        var pattern = new byte[300];
        random.NextBytes(pattern);

        var bytes = new byte[Size];
        int position = 0;
        while (position < Size)
        {
            int length = Math.Min(random.Next(200, 301), Size - position);
            pattern.AsSpan(0, length).CopyTo(bytes.AsSpan(position));
            position += length;
            if (position < Size)
                bytes[position++] = (byte)random.Next(256);
        }

        return bytes;
    }

    private static byte[] Log()
    {
        var random = new Random(42);
        string[] levels = { "INFO", "INFO", "INFO", "WARN", "DEBUG", "ERROR" };
        string[] messages =
        {
            "Request finished HTTP/1.1 POST http://localhost:5000/api/compress?algorithm=lz&mode=parallel - 200",
            "Executing endpoint 'HTTP: POST /api/compress'",
            "Executed endpoint 'HTTP: POST /api/decompress'",
            "Connection id \"0HNQ{0}\" completed keep alive response",
            "User {0} logged in from 10.0.{1}.{2}",
            "Cache miss for key compressor:{0}, loading from provider",
            "Compression of file_{0}.bin finished in {1} ms",
        };

        var text = new StringBuilder(Size + 256);
        var time = new DateTime(2026, 12, 11, 10, 0, 0);
        while (text.Length < Size)
        {
            time = time.AddMilliseconds(random.Next(1, 900));
            string message = string.Format(messages[random.Next(messages.Length)],
                random.Next(1000, 99999), random.Next(256), random.Next(256));
            text.Append(time.ToString("yyyy-MM-dd HH:mm:ss.fff", CultureInfo.InvariantCulture)).Append(" [").Append(levels[random.Next(levels.Length)])
                .Append("] Microsoft.AspNetCore.Hosting.Diagnostics: ").Append(message).Append('\n');
        }

        return Encoding.ASCII.GetBytes(text.ToString(0, Size));
    }

    private static byte[] Text()
    {
        var random = new Random(42);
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

    public static ICompressor Compressor(string algorithm, string counter = "simd") => algorithm switch
    {
        "lz" => new LzCompressor(Parser(counter)),
        "lzh" => new LzhCompressor(new LzhEncoder(Parser(counter)), new LzhDecoder()),
        "brotli" => new BrotliCompressor(),
        _ => throw new ArgumentException("unknown algorithm: " + algorithm),
    };

    public static ICompressor Compressor(string algorithm, ProcessingMode mode, string counter = "simd") => mode switch
    {
        ProcessingMode.Blocks => new BlockCompressor(Compressor(algorithm, counter), new SequentialBlockRunner()),
        ProcessingMode.Parallel => new BlockCompressor(Compressor(algorithm, counter), new ParallelBlockRunner()),
        _ => Compressor(algorithm, counter),
    };

    private static LzParser Parser(string counter) => counter switch
    {
        "scalar" => new LzParser(new ScalarMatchLengthCounter()),
        "simd" => new LzParser(new SimdMatchLengthCounter()),
        _ => throw new ArgumentException("unknown counter: " + counter),
    };
}
