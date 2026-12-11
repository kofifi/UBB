# ZTP

```bash
cd FileCompressor
dotnet run -c Release
```

```bash
cd FileCompressor.Benchmarks
dotnet run -c Release
dotnet run -c Release -- --filter '*.ProcessingModeBenchmarks.*'
dotnet run -c Release -- sizes
dotnet run -c Release -- profile --list
dotnet run -c Release -- profile --scenario S14
dotnet run -c Release -- profile --algorithm lz --counter scalar --mode single --data text --quality 11 --seconds 10
```
