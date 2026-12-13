namespace PetriObj;

public sealed class Model
{
    private readonly IReadOnlyList<PetriObject> _objects;
    private readonly Place[] _places;
    private readonly Transition[] _transitions;
    private readonly Random _random;
    private double _time;

    public Model(IReadOnlyList<PetriObject> objects, Random random)
    {
        _objects = objects;
        _random = random;
        _places = objects.SelectMany(o => o.Places).Distinct().ToArray();
        _transitions = objects.SelectMany(o => o.Transitions).ToArray();
    }

    public TextWriter? Trace { get; set; }

    public event Action? StatisticsReset;

    public void Run(double endTime, double warmup = 0)
    {
        _time = 0;
        var warmedUp = warmup <= 0;
        if (Trace is not null) AttachTrace(Trace);

        InputAll();
        TraceMarks();

        while (true)
        {
            var next = _objects.Min(o => o.NextTime);
            var until = Math.Min(next, endTime);

            if (!warmedUp && until >= warmup)
            {
                Accumulate(warmup - _time);
                _time = warmup;
                ResetStatistics();
                warmedUp = true;
            }
            Accumulate(until - _time);
            _time = until;
            if (next > endTime) break;

            foreach (var obj in Shuffled())
                if (obj.NextTime == _time)
                    obj.Output(_time);
            InputAll();
            TraceMarks();
        }
    }

    private void InputAll()
    {
        bool fired;
        do
        {
            fired = false;
            foreach (var obj in Shuffled())
                fired |= obj.Input(_time, _random);
        } while (fired);
    }

    private PetriObject[] Shuffled()
    {
        var copy = _objects.ToArray();
        _random.Shuffle(copy);
        return copy;
    }

    private void Accumulate(double dt)
    {
        if (dt <= 0) return;
        foreach (var p in _places) p.Accumulate(dt);
        foreach (var t in _transitions) t.Accumulate(dt);
    }

    private void ResetStatistics()
    {
        foreach (var p in _places) p.ResetStatistics();
        foreach (var t in _transitions) t.ResetStatistics();
        StatisticsReset?.Invoke();
    }

    private void AttachTrace(TextWriter w)
    {
        foreach (var obj in _objects)
            foreach (var t in obj.Transitions)
            {
                t.OnEnter += time => w.WriteLine($"{time,12:F3}  вхід   {obj.Name}.{t.Name}");
                t.OnExit += time => w.WriteLine($"{time,12:F3}  вихід  {obj.Name}.{t.Name}");
                t.OnInterrupt += time => w.WriteLine($"{time,12:F3}  переривання  {obj.Name}.{t.Name}");
            }
    }

    private void TraceMarks() =>
        Trace?.WriteLine($"{"",12}  M: {string.Join(", ", _places.Select(p => p.ToString()))}");
}
