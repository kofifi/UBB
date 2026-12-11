using System.Numerics;

namespace FileCompressor.Compression.Lzh;

public static class ValueCode
{
    public static int Symbol(int value) => BitOperations.Log2((uint)value + 1);

    public static uint Extra(int value, int symbol) => (uint)(value + 1 - (1 << symbol));

    public static int Value(int symbol, uint extra) => (1 << symbol) + (int)extra - 1;
}
