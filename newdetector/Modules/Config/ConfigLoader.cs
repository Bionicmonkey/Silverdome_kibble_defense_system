using System.Text.Json;
using System.Text.Json.Serialization;

namespace NewDetector.Config;

/// <summary>
/// Loads and validates configuration from animals.json and system.json files.
/// Returns safe defaults when config files are missing or malformed.
/// </summary>
public static class ConfigLoader
{
    public static AnimalsConfig LoadAnimals(string? path = null)
    {
        var resolvedPath = path ?? Path.Combine(AppContext.BaseDirectory, "animals.json");

        if (!File.Exists(resolvedPath))
        {
            Console.WriteLine($"animals.json not found at '{resolvedPath}', using safe defaults.");
            return new AnimalsConfig();
        }

        try
        {
            var json = File.ReadAllText(resolvedPath);
            var options = new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            };
            var config = JsonSerializer.Deserialize<AnimalsConfig>(json, options);

            if (config is null)
            {
                Console.WriteLine($"animals.json parsed to null at '{resolvedPath}', using safe defaults.");
                return new AnimalsConfig();
            }

            if (config.SpeciesWhitelist is null || config.SpeciesWhitelist.Length == 0)
            {
                Console.WriteLine("animals.json has empty or missing species_whitelist; using safe defaults.");
                return new AnimalsConfig();
            }

            var rawTemplate = string.IsNullOrEmpty(config.PromptTemplate) ? "" : config.PromptTemplate;

            return config with
            {
                PromptTemplate = rawTemplate,
                SpeciesWhitelist = config.SpeciesWhitelist.Distinct().ToArray()
            };
        }
        catch (JsonException ex)
        {
            Console.WriteLine($"Failed to parse animals.json at '{resolvedPath}': {ex.Message}. Using safe defaults.");
            return new AnimalsConfig();
        }
        catch (IOException ex)
        {
            Console.WriteLine($"Error reading animals.json at '{resolvedPath}': {ex.Message}. Using safe defaults.");
            return new AnimalsConfig();
        }
    }

    public static SystemConfig LoadSystem(string? path = null)
    {
        var resolvedPath = path ?? Path.Combine(AppContext.BaseDirectory, "system.json");

        if (!File.Exists(resolvedPath))
        {
            Console.WriteLine($"system.json not found at '{resolvedPath}', using safe defaults.");
            return new SystemConfig();
        }

        try
        {
            var json = File.ReadAllText(resolvedPath);
            var options = new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            };
            var config = JsonSerializer.Deserialize<SystemConfig>(json, options);

            if (config is null)
            {
                Console.WriteLine($"system.json parsed to null at '{resolvedPath}', using safe defaults.");
                return new SystemConfig();
            }

            var defaults = new SystemConfig();
            return config with
            {
                Webcam = config.Webcam ?? defaults.Webcam,
                Detection = config.Detection ?? defaults.Detection,
                Ollama = config.Ollama ?? defaults.Ollama,
                Arm = config.Arm ?? defaults.Arm,
                Alarm = config.Alarm ?? defaults.Alarm
            };
        }
        catch (JsonException ex)
        {
            Console.WriteLine($"Failed to parse system.json at '{resolvedPath}': {ex.Message}. Using safe defaults.");
            return new SystemConfig();
        }
        catch (IOException ex)
        {
            Console.WriteLine($"Error reading system.json at '{resolvedPath}': {ex.Message}. Using safe defaults.");
            return new SystemConfig();
        }
    }
}

public record AnimalsConfig
{
    [JsonPropertyName("good")]
    public string[] Good { get; init; } = ["cat", "dog"];

    [JsonPropertyName("bad")]
    public string[] Bad { get; init; } = ["opossum", "ferret"];

    [JsonPropertyName("prompttemplate")]
    public string PromptTemplate { get; init; } = "";

    [JsonPropertyName("specieswhitelist")]
    public string[] SpeciesWhitelist { get; init; } = ["cat", "dog", "opossum", "ferret"];
}

public record SystemConfig
{
    [JsonPropertyName("webcam")]
    public WebcamConfig? Webcam { get; init; }

    [JsonPropertyName("detection")]
    public DetectionConfig? Detection { get; init; }

    [JsonPropertyName("ollama")]
    public OllamaConfig? Ollama { get; init; }

    [JsonPropertyName("arm")]
    public ArmConfig? Arm { get; init; }

    [JsonPropertyName("alarm")]
    public AlarmConfig? Alarm { get; init; }

    public SystemConfig()
    {
        Webcam = new WebcamConfig();
        Detection = new DetectionConfig();
        Ollama = new OllamaConfig();
        Arm = new ArmConfig();
        Alarm = new AlarmConfig();
    }
}

public record WebcamConfig
{
    [JsonPropertyName("defaultindex")]
    public int DefaultIndex { get; init; } = 0;

    [JsonPropertyName("retryattempts")]
    public int RetryAttempts { get; init; } = 3;

    [JsonPropertyName("retrybackoffseconds")]
    public double RetryBackoffSeconds { get; init; } = 1;
}

public record DetectionConfig
{
    [JsonPropertyName("diff_threshold_percent_day")]
    public double DiffThresholdPercentDay { get; init; } = 3.0;

    [JsonPropertyName("diff_threshold_percent_night")]
    public double DiffThresholdPercentNight { get; init; } = 0.5;

    [JsonPropertyName("scale_max_width")]
    public int ScaleMaxWidth { get; init; } = 800;

    [JsonPropertyName("resize_compare_dims")]
    public int[] ResizeCompareDims { get; init; } = [160, 120];

    [JsonPropertyName("rgb_delta_threshold")]
    public int RgbDeltaThreshold { get; init; } = 15;

    [JsonPropertyName("force_fresh_interval_seconds")]
    public int ForceFreshIntervalSeconds { get; init; } = 60;
}

public record OllamaConfig
{
    [JsonPropertyName("endpoint")]
    public string Endpoint { get; init; } = "http://127.0.0.1:11434";

    [JsonPropertyName("api_path")]
    public string ApiPath { get; init; } = "/api/chat";

    [JsonPropertyName("model")]
    public string Model { get; init; } = "qwencritter25";

    [JsonPropertyName("timeout_seconds")]
    public int TimeoutSeconds { get; init; } = 60;
}

public record ArmConfig
{
    [JsonPropertyName("open_position")]
    public int OpenPosition { get; init; } = 1500;

    [JsonPropertyName("closed_position")]
    public int ClosedPosition { get; init; } = 0;

    [JsonPropertyName("wait_after_move_seconds")]
    public double WaitAfterMoveSeconds { get; init; } = 8;
}

public record AlarmConfig
{
    [JsonPropertyName("cat_alarm_file")]
    public string CatAlarmFile { get; init; } = "Cat Alarm.wav";

    [JsonPropertyName("possum_alarm_file")]
    public string PossumAlarmFile { get; init; } = "Possum Alarm.wav";

    [JsonPropertyName("raccoon_alarm_file")]
    public string RaccoonAlarmFile { get; init; } = "Raccoon Alarm.wav";
}
