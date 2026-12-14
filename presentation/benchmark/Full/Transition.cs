namespace PetriObj;

/// <summary>
/// Перехід у загальному вигляді, як у PetriObjectModelPaint (PetriT): багатоканальний — список
/// моментів виходу маркерів з каналів; дуги з кратністю; ймовірність для розв'язання конфліктів.
/// Інтерфейс збігається зі спрощеним переходом бібліотеки PetriObj, щоб модель не змінювалась.
/// </summary>
public sealed class Transition(string name, Func<double> delay, int priority = 0,
    double probability = 1, int channels = int.MaxValue)
{
    private readonly List<(Place Place, int Count)> _inputs = [];
    private readonly List<(Place Place, int Count)> _informational = [];
    private readonly List<(Place Place, int Count)> _holding = [];
    private readonly List<(Place Place, int Count)> _outputs = [];
    private readonly List<double> _timeOut = [];

    private double _busyTime;
    private double _period;

    public string Name { get; } = name;
    public int Priority { get; } = priority;
    public double Probability { get; } = probability;

    /// <summary>Кількість зайнятих каналів (buffer у PetriT).</summary>
    public int Buffer => _timeOut.Count;

    /// <summary>Найближчий момент виходу серед каналів — перегляд списку, як minEvent у PetriT.</summary>
    public double NextTime
    {
        get
        {
            var min = double.PositiveInfinity;
            foreach (var t in _timeOut)
                if (t < min) min = t;
            return min;
        }
    }

    public double MeanBusy => _period > 0 ? _busyTime / _period : Buffer;
    public int Exited { get; private set; }
    public int Interrupted { get; private set; }

    public event Action<double>? OnEnter;
    public event Action<double>? OnExit;
    public event Action<double>? OnInterrupt;

    public Transition In(Place place, int count = 1) { _inputs.Add((place, count)); return this; }

    public Transition Info(Place place, int count = 1) { _informational.Add((place, count)); return this; }

    public Transition Hold(Place place, int count = 1)
    {
        _holding.Add((place, count));
        place.AddHolder(this);
        return this;
    }

    public Transition Out(Place place, int count = 1) { _outputs.Add((place, count)); return this; }

    internal IEnumerable<Place> Places =>
        _inputs.Concat(_informational).Concat(_holding).Concat(_outputs).Select(a => a.Place);

    // Канали переходу в моделі обмежені позицією Free, тому кількість каналів не обмежується,
    // як і в PetriObjectModelPaint.
    internal bool CanFire =>
        _timeOut.Count < channels
        && _inputs.All(a => a.Place.Marks >= a.Count)
        && _informational.All(a => a.Place.Marks >= a.Count)
        && _holding.All(a => a.Place.Marks >= a.Count);

    internal void Enter(double time)
    {
        foreach (var (place, count) in _inputs) place.Remove(count);
        _timeOut.Add(time + delay());
        OnEnter?.Invoke(time);
        foreach (var (place, _) in _inputs) place.InterruptHolders(time);
    }

    internal void Exit(double time)
    {
        for (var i = _timeOut.Count - 1; i >= 0; i--)
        {
            if (_timeOut[i] != time) continue;
            _timeOut.RemoveAt(i);
            foreach (var (place, count) in _outputs) place.Add(count);
            Exited++;
            OnExit?.Invoke(time);
        }
    }

    internal void Interrupt(double time)
    {
        while (_timeOut.Count > 0)
        {
            _timeOut.RemoveAt(_timeOut.Count - 1);
            foreach (var (place, count) in _inputs) place.Add(count);
            Interrupted++;
            OnInterrupt?.Invoke(time);
        }
    }

    internal bool InterruptedBy(Place place) =>
        _timeOut.Count > 0 && _holding.Any(a => a.Place == place && place.Marks < a.Count);

    internal void Accumulate(double dt)
    {
        _busyTime += _timeOut.Count * dt;
        _period += dt;
    }

    internal void ResetStatistics()
    {
        _busyTime = _period = 0;
        Exited = Interrupted = 0;
    }
}
