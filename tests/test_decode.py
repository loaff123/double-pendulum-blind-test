import pytest
from pendulum.decode import check_clock


def test_wrong_frame_rate_and_timestamps():
    check_clock([0, .008333, .016678], 120)
    for fps in (24,30,60,240):
        with pytest.raises(ValueError):
            check_clock([0, .008333, .016678], fps)
    for t in ([0,0,.0083], [1,.9,.8]):
        with pytest.raises(ValueError):
            check_clock(t)
