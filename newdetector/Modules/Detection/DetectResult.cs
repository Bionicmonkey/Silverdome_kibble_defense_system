namespace NewDetector.Detection;

/// <summary>
/// Result of a detection analysis pass. Contains the list of detected animals (or ["none"]),
/// whether the pass was skipped due to gating logic, and whether this frame is the moment the
/// resolved consensus transitioned from none -> a detected animal (IMPR-01: consensus evidence
/// frames are emitted only at that transition, not on every continuing bad-animal frame).
/// </summary>
public record DetectResult(
    IReadOnlyList<string> Animals,
    bool WasSkipped = false,
    bool IsConsensusTransition = false);
