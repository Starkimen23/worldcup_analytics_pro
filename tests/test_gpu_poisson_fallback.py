from src.simulation.gpu_poisson import detect_gpu_backend, simulate_many_poisson_matches_gpu


def test_gpu_detection_returns_runtime_dict() -> None:
    runtime = detect_gpu_backend()

    assert "gpu_available" in runtime
    assert "recommended_backend" in runtime
    assert "cupy_available" in runtime
    assert "torch_cuda_available" in runtime


def test_gpu_poisson_falls_back_without_required_gpu() -> None:
    results = simulate_many_poisson_matches_gpu(
        [1.3, 1.7],
        [1.1, 1.2],
        n_simulations=1000,
        random_seed=11,
        backend="gpu",
    )

    assert len(results) == 2
    total = (
        results[0]["team_a_win_probability"]
        + results[0]["draw_probability"]
        + results[0]["team_b_win_probability"]
    )
    assert abs(total - 1.0) < 0.01
    assert "backend_used" in results[0]
