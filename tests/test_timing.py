from promptreel.build import timeline
from promptreel.timing import align_starts, caption_groups, caption_size, caption_windows, merge_punct, merge_short, norm_words, shot_times


def W(*spec):
    """W(("In", 0.0, 0.2), ...) -> words list"""
    return [{"id": f"w{i}", "text": t, "start": s, "end": e} for i, (t, s, e) in enumerate(spec)]


def test_norm_words():
    assert norm_words("Eighteen fifty-nine, didn't it?") == ["eighteen", "fifty", "nine", "didnt", "it"]


def test_merge_punct_glues_kokoro_punctuation():
    toks = [{"text": "war", "start": 1.0, "end": 1.4}, {"text": ".", "start": 1.4, "end": 1.5}, {"text": "Over", "start": 1.6, "end": 1.9}]
    w = merge_punct(toks)
    assert [x["text"] for x in w] == ["war.", "Over"] and w[1]["id"] == "w1"


def test_align_handles_tokenisation_differences():
    # the script says "fifty-nine"; the TTS returned it as one word "fifty-nine,"
    words = W(("In", 0.0, 0.2), ("fifty-nine,", 0.3, 0.9), ("a", 1.0, 1.1), ("pig", 1.2, 1.5))
    t = align_starts(["in", "fifty", "nine", "a", "pig"], words)
    assert t == [0.0, 0.3, 0.3, 1.0, 1.2]


def test_align_interpolates_unmatched_words():
    words = W(("one", 0.0, 0.5), ("XXX", 1.0, 1.5), ("three", 2.0, 2.5))
    t = align_starts(["one", "two", "three"], words)
    assert t[0] == 0.0 and t[2] == 2.0 and 0.0 < t[1] < 2.0


def test_shot_times_start_at_first_word_and_cover_the_clip():
    words = W(("A", 0.2, 0.4), ("pig.", 0.5, 0.9), ("It", 1.4, 1.6), ("ran.", 1.7, 2.2))
    shots = [{"say": "A pig."}, {"say": "It ran."}]
    assert shot_times(shots, words, 3.0) == [(0.0, 1.4), (1.4, 3.0)]


def test_merge_short_folds_into_previous_shot():
    shots = [{"say": "a", "t0": 0, "t1": 3}, {"say": "b", "t0": 3, "t1": 3.5, "stamp": {"text": "B"}}, {"say": "c", "t0": 3.5, "t1": 6}]
    out = merge_short(shots, 1.6)
    assert [(s["t0"], s["t1"], s["say"]) for s in out] == [(0, 3.5, "a b"), (3.5, 6, "c")]
    assert out[0]["stamp"] == {"text": "B"}


def test_timeline_has_no_gaps_and_respects_min_shot(plan, cfg):
    words = W(*[(w, 0.1 + i * 0.35, 0.1 + i * 0.35 + 0.3) for i, w in enumerate(" ".join(s["say"] for s in plan["shots"]).split())])
    dur, shots = timeline(plan, words, cfg)
    assert shots[0]["t0"] == 0.0 and shots[-1]["t1"] == dur == round(words[-1]["end"] + cfg["video"]["tail_seconds"], 2)
    assert all(a["t1"] == b["t0"] for a, b in zip(shots, shots[1:]))
    assert all(s["t1"] - s["t0"] >= cfg["video"]["min_shot_seconds"] for s in shots)


def test_caption_groups_max_three_words_and_break_on_punctuation():
    words = W(("one", 0, 1), ("two,", 1, 2), ("three", 2, 3), ("four", 3, 4), ("five", 4, 5), ("six", 5, 6))
    assert [[w["text"] for w in g] for g in caption_groups(words)] == [["one", "two,"], ["three", "four", "five"], ["six"]]


def test_caption_windows_never_overlap():
    words = W(("a", 0.0, 0.3), ("b.", 0.3, 0.6), ("c", 0.7, 1.0))
    g = caption_groups(words)
    win = caption_windows(g, 2.0)
    assert all(a[1] <= b[0] for a, b in zip(win, win[1:]))
    assert win[-1][1] <= 2.0


def test_caption_size_fits_box():
    assert caption_size("HI") == 92
    assert caption_size("A VERY LONG CAPTION LINE HERE") == 48
