"""Command Builder: camera config + Decode Profile -> ffmpeg arguments (ADR 0002)."""
from backend.command import CPU, Profile, build_command
from backend.registry import Camera

CAM = Camera(id=1, name="Cổng", url="rtsp://mediamtx:8554/cam01", fps=15, width=640, height=360)


def value_after(args, flag):
    return args[args.index(flag) + 1]


def test_cpu_profile_reads_rtsp_over_tcp_and_writes_mjpeg_to_stdout():
    args = build_command(CAM, CPU)
    assert args[0] == "ffmpeg"
    assert value_after(args, "-rtsp_transport") == "tcp"
    assert value_after(args, "-fflags") == "nobuffer"
    assert value_after(args, "-i") == CAM.url
    assert args.index("-rtsp_transport") < args.index("-i"), "input options must come before -i"
    vf = value_after(args, "-vf")
    assert vf.startswith("fps=15,scale=640:360")
    assert value_after(args, "-c:v") == "mjpeg"
    assert value_after(args, "-f") == "image2pipe"
    assert args[-1] == "-"


def test_cpu_profile_is_the_default():
    assert build_command(CAM) == build_command(CAM, CPU)


def test_profile_adds_its_input_options_and_filters_before_fps_and_scale():
    gpu = Profile("fake-gpu", input_args=["-hwaccel", "x"], pre_filters=["hwdownload", "format=nv12"])
    args = build_command(CAM, gpu)
    assert args.index("-hwaccel") < args.index("-i")
    assert value_after(args, "-vf").startswith("hwdownload,format=nv12,fps=15,scale=640:360")


def test_cpu_profile_is_chosen_by_default():
    from backend.command import CPU, select_profile
    assert select_profile("cpu") == (CPU, None)


def test_unknown_or_unavailable_profile_falls_back_to_cpu_with_a_reason():
    from backend.command import CPU, select_profile
    profile, reason = select_profile("videotoolbox")
    assert profile == CPU and "videotoolbox" in reason and "cpu" in reason


def test_auto_is_reserved_and_behaves_as_cpu_for_now():
    from backend.command import CPU, select_profile
    profile, reason = select_profile("auto")
    assert profile == CPU and "auto" in reason


def test_each_ffmpeg_uses_one_thread_and_a_cheap_scaler():
    """With one process per camera, one thread each costs ~30% less CPU in total than ffmpeg's default
    threading, and bilinear scaling ~20% less than the default bicubic (measured on 1080p30 -> 640x360@15)."""
    args = build_command(CAM)
    i = args.index("-i")
    assert value_after(args[:i], "-threads") == "1", "decoder: one thread"
    assert value_after(args[i:], "-threads") == "1", "filters and encoder: one thread"
    assert ":flags=bilinear" in value_after(args, "-vf")
