using BenchmarkDotNet.Running;
using FileCompressor.Benchmarks;

if (args.Length > 0 && args[0] == "sizes")
    SizeReport.Print();
else if (args.Length > 0 && args[0] == "profile")
    ProfileRunner.Run(args);
else
    BenchmarkSwitcher.FromAssembly(typeof(TestData).Assembly).Run(args);
