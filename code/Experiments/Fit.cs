// Hypothetical distribution laws with parameters estimated from the sample
abstract record Fit(int Parameters, string Description)
{
    public abstract double Cdf(double x);

    public static Fit Choose(string law, List<double> sample)
    {
        var mean = sample.Average();
        var variance = sample.Sum(v => (v - mean) * (v - mean)) / (sample.Count - 1);
        return law switch
        {
            "normal" => new Normal(mean, Math.Sqrt(variance)),
            "wait" => Waiting.Estimate(mean, variance),
            _ => new Gamma(mean * mean / variance, variance / mean),
        };
    }
}

record Normal(double Mean, double Sd) : Fit(2, $"нормальний, середнє {Mean:F3}, СКВ {Sd:F3}")
{
    public override double Cdf(double x) =>
        double.IsNegativeInfinity(x) ? 0 : double.IsPositiveInfinity(x) ? 1 : 0.5 * Erfc(-(x - Mean) / (Sd * Math.Sqrt(2)));

    // Complementary error function, Numerical Recipes approximation with error below 1.2e-7
    private static double Erfc(double x)
    {
        var z = Math.Abs(x);
        var t = 1 / (1 + 0.5 * z);
        var r = t * Math.Exp(-z * z - 1.26551223 + t * (1.00002368 + t * (0.37409196 + t * (0.09678418 +
                t * (-0.18628806 + t * (0.27886807 + t * (-1.13520398 + t * (1.48851587 +
                t * (-0.82215223 + t * 0.17087277)))))))));
        return x >= 0 ? r : 2 - r;
    }
}

// Gamma law with shape a and scale b estimated by the method of moments
record Gamma(double Shape, double Scale) : Fit(2, $"гамма, форма {Shape:F3}, масштаб {Scale:F3}")
{
    public override double Cdf(double x) =>
        x <= 0 ? 0 : double.IsPositiveInfinity(x) ? 1 : RegularizedLower(Shape, x / Scale);

    // Regularized lower incomplete gamma function P(a, x): series for x < a + 1, continued fraction otherwise
    private static double RegularizedLower(double a, double x)
    {
        var logPrefix = a * Math.Log(x) - x - LogGamma(a);
        if (x < a + 1)
        {
            double sum = 1 / a, term = sum;
            for (var n = 1; n < 1000 && Math.Abs(term) > Math.Abs(sum) * 1e-14; n++)
            {
                term *= x / (a + n);
                sum += term;
            }
            return sum * Math.Exp(logPrefix);
        }
        double b = x + 1 - a, c = 1e300, d = 1 / b, h = d;
        for (var i = 1; i < 1000; i++)
        {
            var an = -i * (i - a);
            b += 2;
            d = an * d + b;
            if (Math.Abs(d) < 1e-300) d = 1e-300;
            c = b + an / c;
            if (Math.Abs(c) < 1e-300) c = 1e-300;
            d = 1 / d;
            var delta = d * c;
            h *= delta;
            if (Math.Abs(delta - 1) < 1e-14) break;
        }
        return 1 - Math.Exp(logPrefix) * h;
    }

    // Lanczos approximation of ln Γ(a)
    private static double LogGamma(double a)
    {
        double[] c = [76.18009172947146, -86.50532032941677, 24.01409824083091,
                      -1.231739572450155, 0.1208650973866179e-2, -0.5395239384953e-5];
        double y = a, tmp = a + 5.5;
        tmp -= (a + 0.5) * Math.Log(tmp);
        var ser = 1.000000000190015;
        foreach (var ci in c) ser += ci / ++y;
        return -tmp + Math.Log(2.5066282746310005 * ser / a);
    }
}

// Transfer time T = S + W: transmission time S ~ U(a; b) from the model parameters and waiting time W,
// equal to 0 with probability q and exponential with mean theta otherwise.
// q and theta are estimated by the method of moments: E W = (1 - q) theta, D W = (1 - q^2) theta^2.
record Waiting(double A, double B, double Q, double Theta)
    : Fit(2, $"U({A}; {B}) + W, P(W = 0) = {Q:F3}, середнє W > 0: {Theta:F3}")
{
    public static Waiting Estimate(double mean, double variance, double a = 4, double b = 10)
    {
        var meanW = mean - (a + b) / 2;
        var varW = variance - (b - a) * (b - a) / 12;
        var theta = (varW + meanW * meanW) / (2 * meanW);
        return new Waiting(a, b, 1 - meanW / theta, theta);
    }

    public override double Cdf(double x)
    {
        if (double.IsNegativeInfinity(x)) return 0;
        if (double.IsPositiveInfinity(x)) return 1;
        var uniform = Math.Clamp((x - A) / (B - A), 0, 1);
        return Q * uniform + (1 - Q) * (H(x - A) - H(x - B)) / (B - A);
    }

    // Integral of the exponential CDF from 0 to y
    private double H(double y) => y <= 0 ? 0 : y - Theta * (1 - Math.Exp(-y / Theta));
}
