namespace PetriObj;

public sealed class Place(string name, int marks = 0)
{
    private double _area;
    private double _period;
    private readonly List<Transition> _holders = [];

    public string Name { get; } = name;
    public int Marks { get; private set; } = marks;

    public double Mean => _period > 0 ? _area / _period : Marks;
    public int Max { get; private set; } = marks;

    internal void Add()
    {
        Marks++;
        if (Marks > Max) Max = Marks;
    }

    internal void Remove() => Marks--;

    internal void AddHolder(Transition transition) => _holders.Add(transition);

    /// <summary>Переривання переходів, що утримують позицію, яка лишилась без маркерів.</summary>
    internal void InterruptHolders(double time)
    {
        foreach (var t in _holders)
            if (t.InterruptedBy(this))
                t.Interrupt(time);
    }

    internal void Accumulate(double dt)
    {
        _area += Marks * dt;
        _period += dt;
    }

    internal void ResetStatistics()
    {
        _area = _period = 0;
        Max = Marks;
    }

    public override string ToString() => $"{Name}={Marks}";
}
