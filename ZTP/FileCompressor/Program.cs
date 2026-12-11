using System.Diagnostics;
using FileCompressor.Compression;
using FileCompressor.Compression.Blocks;
using FileCompressor.Compression.Brotli;
using FileCompressor.Compression.Lz;
using FileCompressor.Compression.Lz.Matching;
using FileCompressor.Compression.Lzh;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddSingleton<IMatchLengthCounter, SimdMatchLengthCounter>();
builder.Services.AddSingleton<ILzParser, LzParser>();
builder.Services.AddKeyedSingleton<IBlockRunner, SequentialBlockRunner>(ProcessingMode.Blocks);
builder.Services.AddKeyedSingleton<IBlockRunner, ParallelBlockRunner>(ProcessingMode.Parallel);
builder.Services.AddSingleton<LzhEncoder>();
builder.Services.AddSingleton<LzhDecoder>();
builder.Services.AddSingleton<ICompressor, BrotliCompressor>();
builder.Services.AddSingleton<ICompressor, LzCompressor>();
builder.Services.AddSingleton<ICompressor, LzhCompressor>();
builder.Services.AddSingleton<ICompressorProvider, CompressorProvider>();

var app = builder.Build();

app.UseDefaultFiles();
app.UseStaticFiles();

app.MapPost("/api/compress", async (HttpRequest request, HttpResponse response, ICompressorProvider compressors, int quality = 11, string algorithm = "brotli", string mode = "single") =>
{
    byte[] input = await ReadBody(request);
    if (input.Length == 0)
        return Results.BadRequest(new { error = "empty file" });

    if (!Enum.TryParse(mode, true, out ProcessingMode processing))
        return Results.BadRequest(new { error = "unknown mode: " + mode });

    return Run(response, input, () => compressors.GetCompressor(algorithm, processing).Compress(input, quality));
});

app.MapPost("/api/decompress", async (HttpRequest request, HttpResponse response, ICompressorProvider compressors, string algorithm = "brotli", string mode = "single") =>
{
    byte[] input = await ReadBody(request);
    if (input.Length == 0)
        return Results.BadRequest(new { error = "empty file" });

    if (!Enum.TryParse(mode, true, out ProcessingMode processing))
        return Results.BadRequest(new { error = "unknown mode: " + mode });

    return Run(response, input, () => compressors.GetDecompressor(algorithm, processing, input).Decompress(input));
});

app.Run();

static async Task<byte[]> ReadBody(HttpRequest request)
{
    using var buffer = new MemoryStream();
    await request.Body.CopyToAsync(buffer);
    return buffer.ToArray();
}

static IResult Run(HttpResponse response, byte[] input, Func<byte[]> work)
{
    byte[] output;
    var clock = Stopwatch.StartNew();

    try
    {
        output = work();
    }
    catch (CompressionException error)
    {
        return Results.BadRequest(new { error = error.Message });
    }

    clock.Stop();

    response.Headers["X-Original-Size"] = input.Length.ToString();
    response.Headers["X-Result-Size"] = output.Length.ToString();
    response.Headers["X-Elapsed-Ms"] = clock.ElapsedMilliseconds.ToString();

    return Results.Bytes(output, "application/octet-stream");
}
