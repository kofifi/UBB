using BenchmarkDotNet.Running;
using FileCompressor.Benchmarks;

if (args.Length > 0 && args[0] == "sizes")
    SizeReport.Print();
else
    BenchmarkSwitcher.FromAssembly(typeof(TestData).Assembly).Run(args);
