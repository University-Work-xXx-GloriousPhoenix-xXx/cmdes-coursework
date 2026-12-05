namespace PetriObj;

public sealed class SampleStatistics
{
    private int _count;
    private double _squaredDeviations;

    public double Mean { get; private set; }
    public double StdDev => _count > 1 ? Math.Sqrt(_squaredDeviations / (_count - 1)) : 0;
    public double Min { get; private set; } = double.PositiveInfinity;
    public double Max { get; private set; } = double.NegativeInfinity;

    public void Add(double x)
    {
        _count++;
        var delta = x - Mean;
        Mean += delta / _count;
        _squaredDeviations += delta * (x - Mean);
        if (x < Min) Min = x;
        if (x > Max) Max = x;
    }

    public void Reset()
    {
        _count = 0;
        Mean = _squaredDeviations = 0;
        Min = double.PositiveInfinity;
        Max = double.NegativeInfinity;
    }
}
