"""Scan points: the hexagon pattern, and a map keeping which of them are done."""

import math

import pytest

from rs_core import coverage, guide, measure, survey

MOON = 2_082_921.75     # metres: HIP 20935 B 1 a
CENTRE = (79.69, -101.54)


class TestPoints:
    def test_six_per_ring_at_the_guide_radii(self):
        spots = survey.points(3)
        radii = [round(math.hypot(x, y)) for x, y in spots]
        assert radii == [3400] * 6 + [5500] * 12

    def test_first_stop_north_then_clockwise(self):
        first, second = survey.points(1)[:2]
        assert first == pytest.approx((0.0, 3400.0))
        assert second[0] > 0 and second == pytest.approx((3400 * math.sin(math.radians(60)), 1700.0))

    def test_second_ring_is_turned_30_degrees(self):
        bearings = sorted(round(math.degrees(math.atan2(x, y))) % 360
                          for x, y in survey.points(2)[6:])
        assert bearings == [30, 90, 150, 210, 270, 330]

    def test_adding_a_ring_keeps_the_earlier_stops(self):
        assert survey.points(3)[:6] == survey.points(1)
        assert survey.points(3)[:12] == survey.points(2)

    def test_no_rings_no_points(self):
        assert survey.points(0) == [] and survey.points(-1) == []

    def test_no_stop_within_scanner_reach_of_another(self):
        spots = survey.points(3)
        gaps = [math.hypot(ax - bx, ay - by) for i, (ax, ay) in enumerate(spots)
                for bx, by in spots[i + 1:]]
        assert min(gaps) > coverage.SCAN_RADIUS_M


class TestBorder:
    def test_no_border_all_rings(self):
        assert survey.rings_within() == 3 and survey.rings_within(None) == 3

    def test_rings_past_the_border_are_left_out(self):
        assert survey.rings_within(3399) == 0
        assert survey.rings_within(3400) == 1
        assert survey.rings_within(5499) == 1
        assert survey.rings_within(5500) == 3


class TestLatLon:
    def test_is_to_metres_backwards(self):
        for x, y in survey.points(3):
            back = measure.to_metres([survey.latlon(x, y, CENTRE, MOON)], MOON, origin=CENTRE)[0]
            assert back == pytest.approx((x, y), abs=0.01)

    def test_great_circle_distance_is_the_ring_radius(self):
        # Flat against great circle at 79.7 degrees north: within 2 % at 5.5 km.
        for x, y in survey.points(3):
            lat, lon = survey.latlon(x, y, CENTRE, MOON)
            away = guide.distance(*CENTRE, lat, lon, MOON)
            assert away == pytest.approx(math.hypot(x, y), rel=0.02)

    def test_longitude_wraps_at_180(self):
        lat, lon = survey.latlon(5000.0, 0.0, (0.0, 179.99), MOON)
        assert -180.0 <= lon < -179.0 and lat == 0.0


class TestProgress:
    def test_reached_within_done_m_only(self):
        spots = survey.points(1)
        assert survey.reached(spots, 0.0, 3400.0 - survey.DONE_M) == {0}
        assert survey.reached(spots, 0.0, 3400.0 - survey.DONE_M - 1) == set()
        assert survey.reached(spots, 0.0, 0.0) == set()

    def test_landing_where_the_arrow_reads_here_counts(self):
        assert survey.ARRIVE_M < survey.DONE_M

    def test_nearest_skips_the_done(self):
        spots = survey.points(1)
        assert survey.nearest(spots, set(), 100.0, 3000.0) == 0
        assert survey.nearest(spots, {0}, 100.0, 3000.0) == 1
        assert survey.nearest(spots, {0, 1}, 100.0, 3000.0) == 5
        assert survey.nearest(spots, set(range(6)), 0.0, 0.0) is None
        assert survey.nearest([], set(), 0.0, 0.0) is None


class TestSaved:
    def test_round_trip(self):
        cover = coverage.Coverage("B 1 a", *CENTRE, MOON)
        cover.recenter(*CENTRE)
        cover.survey, cover.survey_done = 2, {0, 7}
        data = cover.to_dict()
        assert data["survey"] == 2 and data["survey_done"] == [0, 7]
        back = coverage.Coverage.from_dict("B 1 a", data, "map 1")
        assert back.survey == 2 and back.survey_done == {0, 7}

    def test_a_map_without_scan_points_saves_none(self):
        cover = coverage.Coverage("B 1 a", *CENTRE, MOON)
        assert "survey" not in cover.to_dict() and "survey_done" not in cover.to_dict()
        back = coverage.Coverage.from_dict("B 1 a", cover.to_dict())
        assert back.survey == 0 and back.survey_done == set()

    def test_a_new_centre_forgets_the_done(self):
        cover = coverage.Coverage("B 1 a", *CENTRE, MOON)
        cover.recenter(*CENTRE)
        cover.survey, cover.survey_done = 1, {0, 1}
        cover.recenter(CENTRE[0] + 0.01, CENTRE[1])
        assert cover.survey == 1 and cover.survey_done == set()


class TestDrawn:
    def at(self, image, side, view, x, y):
        return image.getpixel((round(side / 2 + x * side / (2 * view)),
                               round(side / 2 - y * side / (2 * view))))

    def test_a_diamond_per_state(self):
        cover = coverage.Coverage("B 1 a", *CENTRE, MOON)
        cover.recenter(*CENTRE)
        side, view = 480, coverage.VIEW_M
        plain = coverage.render(cover, 0.0, 0.0, 0, side)
        stops = [(0.0, 3400.0, "target"), (3400.0, 0.0, "done"), (0.0, -3400.0, "todo")]
        drawn = coverage.render(cover, 0.0, 0.0, 0, side, survey=stops)
        assert self.at(drawn, side, view, 0.0, 3400.0) == coverage.SURVEY
        assert self.at(drawn, side, view, 3400.0, 0.0) == coverage.SURVEY_DONE
        # Hollow: the middle of a stop to fly to is the map under it.
        assert self.at(drawn, side, view, 0.0, -3400.0) == self.at(plain, side, view, 0.0, -3400.0)
        r = round(coverage._mark_radius(side) * 1.5) + 1
        cx, cy = round(side / 2), round(side / 2 + 3400.0 * side / (2 * view))
        outline = drawn.crop((cx - r, cy - r, cx + r + 1, cy + r + 1)).getdata()
        assert sum(1 for pixel in outline if pixel == coverage.SURVEY) >= 8

    def test_no_stops_same_picture(self):
        cover = coverage.Coverage("B 1 a", *CENTRE, MOON)
        cover.recenter(*CENTRE)
        assert (coverage.render(cover, 0.0, 0.0, 0, 240).tobytes()
                == coverage.render(cover, 0.0, 0.0, 0, 240, survey=()).tobytes())
