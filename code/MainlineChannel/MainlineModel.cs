using PetriObj;

namespace MainlineChannel;

public sealed class MainlineModel
{
    private readonly Parameters _p;
    private readonly Place _storage;
    private readonly Place _mainActive;
    private readonly Transition _processMain, _processExtra;

    private readonly LinkedList<double> _queue = new();
    private double _mainMessage, _extraMessage;

    public Model Model { get; }
    public SampleStatistics TransferTime { get; } = new();

    public event Action<double, double>? Delivered;

    public MainlineModel(Parameters p, int seed)
    {
        _p = p;
        var random = new Random(seed);

        var generator = Generator(random, out _storage);
        var breaks = BreaksRepair(random, out _mainActive, out var extraActive);
        // the main channel can fail, so its transfer holds Main active and is interrupted at the
        // moment of failure; the backup channel finishes a transfer started before it is switched off
        var main = Channel("Main channel", "Main", random, _storage, _mainActive, interruptible: true);
        var extra = Channel("Extra channel", "Extra", random, _storage, extraActive, interruptible: false);

        Model = new Model([generator, main, extra, breaks], random);

        _processMain = main["Process"];
        _processExtra = extra["Process"];

        generator["Receive"].OnExit += t => _queue.AddLast(t);
        _processMain.OnEnter += _ => _mainMessage = Dequeue();
        _processMain.OnExit += t => Deliver(t, _mainMessage);
        _processMain.OnInterrupt += _ => _queue.AddFirst(_mainMessage);
        _processExtra.OnEnter += _ => _extraMessage = Dequeue();
        _processExtra.OnExit += t => Deliver(t, _extraMessage);
        Model.StatisticsReset += TransferTime.Reset;
    }

    public Results Run(double endTime, double warmup = 0)
    {
        Model.Run(endTime, warmup);
        if (_queue.Count != _storage.Marks)
            throw new InvalidOperationException("Черга повідомлень не відповідає маркуванню Storage.");

        var period = endTime - warmup;
        int main = _processMain.Exited, extra = _processExtra.Exited, interrupted = _processMain.Interrupted;
        var profit = main * (_p.ProfitMain - _p.PenaltyPerSecond * _p.K)
                   + extra * (_p.ProfitBackup - _p.PenaltyPerSecond * _p.K);

        return new Results(
            Period: period,
            TransmittedMain: main,
            TransmittedExtra: extra,
            Interrupted: interrupted,
            UtilizationMain: _processMain.MeanBusy,
            UtilizationExtra: _processExtra.MeanBusy,
            MainAvailability: _mainActive.Mean,
            MeanQueue: _storage.Mean,
            MaxQueue: _storage.Max,
            Profit: profit,
            TransferTimeMean: TransferTime.Mean,
            TransferTimeStdDev: TransferTime.StdDev,
            TransferTimeMin: TransferTime.Min,
            TransferTimeMax: TransferTime.Max);
    }

    private void Deliver(double time, double arrival)
    {
        TransferTime.Add(time - arrival);
        Delivered?.Invoke(time, time - arrival);
    }

    private double Dequeue()
    {
        var t = _queue.First!.Value;
        _queue.RemoveFirst();
        return t;
    }

    private PetriObject Generator(Random random, out Place storage)
    {
        var o = new PetriObject("Generator");
        var ready = new Place("Ready", 1);
        storage = new Place("Storage");
        o.Add(new Transition("Receive", Dist.Unif(random, _p.ArrivalMean, _p.ArrivalDev)))
            .In(ready).Out(ready).Out(storage);
        return o;
    }

    private PetriObject Channel(string name, string label, Random random,
        Place storage, Place active, bool interruptible)
    {
        var o = new PetriObject(name);
        var free = new Place($"{label} free", 1);
        var output = new Place($"{label} output");
        var process = o.Add(new Transition("Process", Dist.Unif(random, _p.TransmitMean, _p.TransmitDev), priority: 1))
            .In(storage).In(free).Out(free).Out(output);
        if (interruptible) process.Hold(active);
        else process.Info(active);
        return o;
    }

    private PetriObject BreaksRepair(Random random,
        out Place mainActive, out Place extraActive)
    {
        var o = new PetriObject("Breaks&Repair");
        mainActive = new Place("Main active", 1);
        extraActive = new Place("Extra active");
        var repaired = new Place("Repaired", 1);
        var broken = new Place("Broken");
        var toDeactivate = new Place("To deactivate");
        var toActivate = new Place("To activate");
        var toReactivate = new Place("To reactivate");

        o.Add(new Transition("Break timeout", Dist.Unif(random, _p.FailureMean + _p.K, _p.FailureDev)))
            .In(repaired).Out(toDeactivate).Out(broken);
        o.Add(new Transition("Deactivate main", Dist.Const(0)))
            .In(toDeactivate).In(mainActive).Out(toActivate);
        o.Add(new Transition("Activate extra", Dist.Const(_p.BackupStartup)))
            .In(toActivate).Out(extraActive);
        o.Add(new Transition("Repair timeout", Dist.Unif(random, _p.RepairMean, _p.RepairDev)))
            .In(broken).Out(repaired).Out(toReactivate);
        o.Add(new Transition("Reactivate main", Dist.Const(0)))
            .In(toReactivate).In(extraActive).Out(mainActive);
        return o;
    }
}
