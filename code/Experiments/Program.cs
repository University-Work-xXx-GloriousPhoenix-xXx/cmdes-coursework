using System.Globalization;
using MainlineChannel;

CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
Console.OutputEncoding = System.Text.Encoding.UTF8;

var command = args.Length > 0 ? args[0] : "";
var outDir = Text("--out", ".");
Directory.CreateDirectory(outDir);

var time = Arg("--time", 200_000);
var warmup = Arg("--warmup", 2_000);
var runs = (int)Arg("--runs", 20);
var k = Arg("--k", 0);

// Parameters of the system changed by the proposals of section 5; the rest are from the task
var task = new Parameters();
var parameters = task with
{
    RepairMean = Arg("--repair", task.RepairMean),
    RepairDev = Arg("--repair-dev", task.RepairDev),
    BackupStartup = Arg("--startup", task.BackupStartup),
    PenaltyPerSecond = Arg("--penalty", task.PenaltyPerSecond),
};

switch (command)
{
    case "transient": Transient(); break;
    case "pilot": Pilot(); break;
    case "grid": Grid(); break;
    case "optimum": Optimum(); break;
    case "distribution": Distribution(); break;
    default:
        Console.WriteLine("Команди: transient | pilot | grid | optimum | distribution");
        break;
}

// Responses of one run: profit per hour and the characteristics of the optimum
static double[] Responses(Results r) =>
[
    r.ProfitRate * 3600, r.UtilizationMain, r.UtilizationExtra, r.MainAvailability,
    r.InterruptRate * 3600, r.InterruptShare * 100, r.MeanQueue, r.TransferTimeMean, r.TransferTimeStdDev,
    r.TransferTimeMin, r.TransferTimeMax,
];

static string[] ResponseNames() =>
    ["profit", "umain", "uextra", "avail", "interrupt_rate", "interrupt_share", "queue", "tmean", "tsd", "tmin", "tmax"];

Results Simulate(double k, int seed, double time, double warmup) =>
    new MainlineModel(parameters with { K = k }, seed).Run(time, warmup);

// Means over the interval of length t after the warmup for several seeds at checkpoints t,
// to find the run length (methodology, formula 3.1). A run with the same seed and a shorter
// end time is the prefix of the longer run, so the values of one seed form the trajectory of one run.
void Transient()
{
    var seeds = (int)Arg("--seeds", 5);
    var step = Arg("--step", 2_000);
    var checkpoints = Enumerable.Range(1, (int)(time / step)).Select(i => i * step).ToArray();
    var profit = new double[checkpoints.Length, seeds];
    var umain = new double[checkpoints.Length, seeds];
    Parallel.For(0, checkpoints.Length * seeds, i =>
    {
        int c = i / seeds, s = i % seeds;
        var r = Simulate(k, s + 1, warmup + checkpoints[c], warmup);
        profit[c, s] = r.ProfitRate * 3600;
        umain[c, s] = r.UtilizationMain;
    });

    using var w = new StreamWriter(Path.Combine(outDir, "transient.csv"));
    w.WriteLine("t," + string.Join(",", Enumerable.Range(1, seeds).Select(s => $"p{s}"))
                + "," + string.Join(",", Enumerable.Range(1, seeds).Select(s => $"u{s}")));
    for (var c = 0; c < checkpoints.Length; c++)
        w.WriteLine($"{checkpoints[c]}," + string.Join(",", Row(profit, c).Select(v => v.ToString("F2")))
                    + "," + string.Join(",", Row(umain, c).Select(v => v.ToString("F5"))));

    var final = Row(profit, checkpoints.Length - 1).Average();
    Console.WriteLine($"T(прибуток, 1 %) = {Settled(profit, checkpoints, 0.01 * final)} с");
    Console.WriteLine($"T(завантаження основного, 0,01) = {Settled(umain, checkpoints, 0.01)} с");
}

// The first checkpoint after which the means of all seeds differ by less than eps
static double Settled(double[,] values, double[] checkpoints, double eps)
{
    var settled = checkpoints[^1];
    for (var c = checkpoints.Length - 1; c >= 0; c--)
    {
        var row = Row(values, c);
        if (row.Max() - row.Min() >= eps) break;
        settled = checkpoints[c];
    }
    return settled;
}

static double[] Row(double[,] a, int r) => Enumerable.Range(0, a.GetLength(1)).Select(c => a[r, c]).ToArray();

// Pilot series: standard deviations of the responses and the number of runs n = 20 sigma^2 / eps^2
void Pilot()
{
    var data = Series(k, runs);
    using var w = new StreamWriter(Path.Combine(outDir, "pilot.csv"));
    w.WriteLine("seed," + string.Join(",", ResponseNames()));
    for (var i = 0; i < runs; i++)
        w.WriteLine($"{i + 1}," + string.Join(",", data[i].Select(v => v.ToString("F5"))));

    var p = Column(data, 0);
    var um = Column(data, 1);
    var ue = Column(data, 2);
    Console.WriteLine($"Прибуток: середнє {p.Average():F2}, СКВ {StdDev(p):F2}, n = {Needed(StdDev(p), 0.01 * p.Average())}");
    Console.WriteLine($"Завантаження основного: середнє {um.Average():F4}, СКВ {StdDev(um):F5}, n = {Needed(StdDev(um), 0.01)}");
    Console.WriteLine($"Завантаження резервного: середнє {ue.Average():F4}, СКВ {StdDev(ue):F5}, n = {Needed(StdDev(ue), 0.01)}");
}

static int Needed(double sigma, double eps) => (int)Math.Ceiling(20 * sigma * sigma / (eps * eps));

// Series of runs with seeds 1..n: the same seeds for every k (common random numbers)
double[][] Series(double kk, int n)
{
    var data = new double[n][];
    Parallel.For(0, n, i => data[i] = Responses(Simulate(kk, i + 1, time, warmup)));
    return data;
}

static double[] Column(double[][] data, int c) => data.Select(r => r[c]).ToArray();

static double StdDev(double[] x)
{
    var m = x.Average();
    return Math.Sqrt(x.Sum(v => (v - m) * (v - m)) / (x.Length - 1));
}

// Half-width of the confidence interval with probability 0.95 from Chebyshev's inequality
static double HalfWidth(double[] x) => Math.Sqrt(20) * StdDev(x) / Math.Sqrt(x.Length);

// Profit and characteristics for k = from, from + step, ..., to and the paired difference
// of profit with k = from (the same seeds, common random numbers)
void Grid()
{
    double from = Arg("--from", 0), to = Arg("--to", 1_000), step = Arg("--step", 100);
    var name = Text("--name", "grid");
    using var w = new StreamWriter(Path.Combine(outDir, $"{name}.csv"));
    w.WriteLine("k,profit,profit_hw,diff,diff_hw,umain,uextra,avail,interrupt_rate,tmean");
    double[]? first = null;
    for (var kk = from; kk <= to + 1e-9; kk += step)
    {
        var data = Series(kk, runs);
        var p = Column(data, 0);
        first ??= p;
        var d = p.Zip(first, (x, y) => x - y).ToArray();
        var dhw = d.Any(v => v != 0) ? HalfWidth(d) : 0;
        w.WriteLine($"{kk},{p.Average():F2},{HalfWidth(p):F2},{d.Average():F2},{dhw:F2}," +
                    $"{Column(data, 1).Average():F4},{Column(data, 2).Average():F4}," +
                    $"{Column(data, 3).Average():F4},{Column(data, 4).Average():F3},{Column(data, 7).Average():F3}");
        Console.WriteLine($"k = {kk}: прибуток {p.Average():F2} ± {HalfWidth(p):F2}, різниця з k = {from}: {d.Average():F2} ± {dhw:F2}");
    }
}

// Characteristics of the system in the chosen mode: mean, standard deviation, half-width
void Optimum()
{
    var data = Series(k, runs);
    var names = ResponseNames();
    using var w = new StreamWriter(Path.Combine(outDir, "optimum.csv"));
    w.WriteLine("response,mean,sd,hw");
    for (var c = 0; c < names.Length; c++)
    {
        var x = Column(data, c);
        w.WriteLine($"{names[c]},{x.Average():F5},{StdDev(x):F5},{HalfWidth(x):F5}");
        Console.WriteLine($"{names[c],-16} {x.Average(),12:F4} ± {HalfWidth(x):F4}");
    }
}

// Transfer times of individual messages after the transient period, histogram and the chi-square test
void Distribution()
{
    var every = (int)Arg("--every", 1);
    var width = Arg("--width", 1);
    var model = new MainlineModel(parameters with { K = k }, (int)Arg("--seed", 1));
    var sample = new List<double>();
    var count = 0;
    model.Delivered += (t, x) =>
    {
        if (t >= warmup && count++ % every == 0) sample.Add(x);
    };
    model.Run(time, warmup);

    var mean = sample.Average();
    var sd = StdDev(sample.ToArray());
    Console.WriteLine($"n = {sample.Count}, середнє {mean:F3}, СКВ {sd:F3}, min {sample.Min():F3}, max {sample.Max():F3}");

    var fit = Fit.Choose(Text("--law", "gamma"), sample);
    Console.WriteLine($"Гіпотеза: {fit.Description}");

    var bins = Histogram(sample, width, fit, out var chi2, out var df);
    using var w = new StreamWriter(Path.Combine(outDir, "distribution.csv"));
    w.WriteLine("left,right,observed,expected");
    foreach (var b in bins)
    {
        var left = double.IsInfinity(b.Left) ? Math.Floor(sample.Min()) : b.Left;
        var right = double.IsInfinity(b.Right) ? Math.Ceiling(sample.Max()) : b.Right;
        w.WriteLine($"{left:F2},{right:F2},{b.Observed},{b.Expected:F2}");
    }
    Console.WriteLine($"χ² = {chi2:F2}, ступенів свободи {df}, критичне значення (0,05) {ChiSquareCritical(df):F2}");
}

// Bins of the given width; the last bins are merged until each expects at least 5 values
static List<Bin> Histogram(List<double> sample, double width, Fit fit, out double chi2, out int df)
{
    var lo = Math.Floor(sample.Min() / width) * width;
    var bins = new List<Bin>();
    for (var left = lo; left < sample.Max(); left += width)
        bins.Add(new Bin(left, left + width, 0, 0));
    foreach (var x in sample)
    {
        var i = Math.Min((int)((x - lo) / width), bins.Count - 1);
        bins[i] = bins[i] with { Observed = bins[i].Observed + 1 };
    }
    bins[0] = bins[0] with { Left = double.NegativeInfinity };
    bins[^1] = bins[^1] with { Right = double.PositiveInfinity };
    for (var i = 0; i < bins.Count; i++)
        bins[i] = bins[i] with { Expected = sample.Count * (fit.Cdf(bins[i].Right) - fit.Cdf(bins[i].Left)) };

    var merged = new List<Bin>();
    foreach (var b in bins)
    {
        if (merged.Count > 0 && merged[^1].Expected < 5)
            merged[^1] = merged[^1] with { Right = b.Right, Observed = merged[^1].Observed + b.Observed, Expected = merged[^1].Expected + b.Expected };
        else merged.Add(b);
    }
    while (merged.Count > 1 && merged[^1].Expected < 5)
    {
        var last = merged[^1];
        merged.RemoveAt(merged.Count - 1);
        merged[^1] = merged[^1] with { Right = last.Right, Observed = merged[^1].Observed + last.Observed, Expected = merged[^1].Expected + last.Expected };
    }

    chi2 = merged.Sum(b => (b.Observed - b.Expected) * (b.Observed - b.Expected) / b.Expected);
    df = merged.Count - 1 - fit.Parameters;
    return merged;
}

// Wilson-Hilferty approximation of the chi-square quantile for probability 0.95
static double ChiSquareCritical(int df)
{
    const double z = 1.6448536;
    var a = 2.0 / (9 * df);
    return df * Math.Pow(1 - a + z * Math.Sqrt(a), 3);
}

double Arg(string name, double fallback)
{
    var i = Array.IndexOf(args, name);
    return i >= 0 && i + 1 < args.Length ? double.Parse(args[i + 1], CultureInfo.InvariantCulture) : fallback;
}

string Text(string name, string fallback)
{
    var i = Array.IndexOf(args, name);
    return i >= 0 && i + 1 < args.Length ? args[i + 1] : fallback;
}

record Bin(double Left, double Right, int Observed, double Expected);
