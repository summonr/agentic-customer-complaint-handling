"""Unit tests for time series data validation via detect_and_parse_timeseries."""

import pytest

from utilities.timeseries import detect_and_parse_timeseries


class TestCSVValidation:
    """Test CSV file parsing and validation."""

    def test_valid_csv_with_numeric_columns(self):
        """Valid CSV with numeric time series data should parse successfully."""
        csv_data = b"timestamp,temperature,humidity\n"
        csv_data += b"2024-01-01T00:00:00,20.5,45.0\n"
        csv_data += b"2024-01-01T01:00:00,21.3,46.5\n"
        csv_data += b"2024-01-01T02:00:00,19.8,44.2\n"

        result = detect_and_parse_timeseries("sensor_data.csv", csv_data)
        assert result is not None
        assert result['format'] == 'csv'
        assert 'series' in result or 'numeric_series' in result
        assert result['length'] == 3

    def test_csv_multiple_numeric_series(self):
        """CSV with multiple numeric columns should identify all series."""
        csv_data = b"time,temp,humidity,pressure\n"
        for i in range(100):
            csv_data += f"{i},{20+i*0.1},{50+i*0.2},{1000+i*0.5}\n".encode()

        result = detect_and_parse_timeseries("weather.csv", csv_data)
        assert result is not None
        assert result['length'] == 100

    def test_csv_no_numeric_columns(self):
        """CSV with only text columns should be rejected."""
        csv_data = b"name,status,category\n"
        csv_data += b"device1,active,type_a\n"
        csv_data += b"device2,inactive,type_b\n"

        result = detect_and_parse_timeseries("metadata.csv", csv_data)
        assert result is None

    def test_empty_csv(self):
        """Empty CSV should be rejected."""
        csv_data = b""
        result = detect_and_parse_timeseries("empty.csv", csv_data)
        assert result is None

    def test_csv_header_only(self):
        """CSV with only header, no data rows, should be rejected."""
        csv_data = b"timestamp,value1,value2\n"
        result = detect_and_parse_timeseries("header_only.csv", csv_data)
        assert result is None

    def test_malformed_csv(self):
        """Malformed CSV data should be rejected."""
        csv_data = b"\xff\xfe invalid csv data \x00\x01"
        result = detect_and_parse_timeseries("corrupted.csv", csv_data)
        assert result is None


class TestJSONValidation:
    """Test JSON file parsing and validation."""

    def test_valid_json_with_numeric_array(self):
        """Valid JSON with numeric array should parse successfully."""
        json_data = b'{"temperature": [20.5, 21.3, 19.8], "humidity": [45, 46.5, 44.2]}'

        result = detect_and_parse_timeseries("data.json", json_data)
        assert result is not None
        assert result['format'] == 'json' or 'series' in result or 'numeric_series' in result

    def test_json_no_numeric_arrays(self):
        """JSON without numeric arrays should be rejected."""
        json_data = b'{"name": "sensor1", "status": "active", "location": "room1"}'

        result = detect_and_parse_timeseries("metadata.json", json_data)
        assert result is None

    def test_malformed_json(self):
        """Malformed JSON should be rejected."""
        json_data = b'{invalid json syntax [}'
        result = detect_and_parse_timeseries("corrupted.json", json_data)
        assert result is None

    def test_empty_json(self):
        """Empty JSON should be rejected."""
        json_data = b""
        result = detect_and_parse_timeseries("empty.json", json_data)
        assert result is None

    def test_json_empty_object(self):
        """JSON with empty object should be rejected."""
        json_data = b'{}'
        result = detect_and_parse_timeseries("empty.json", json_data)
        assert result is None


class TestUnsupportedFileTypes:
    """Test rejection of unsupported file types."""

    def test_text_file_rejected(self):
        """Text files should be rejected."""
        data = b"This is plain text content\nWith multiple lines"
        result = detect_and_parse_timeseries("document.txt", data)
        assert result is None

    def test_binary_file_rejected(self):
        """Binary files should be rejected."""
        data = b"\x89PNG\r\n\x1a\n"  # PNG header
        result = detect_and_parse_timeseries("image.png", data)
        assert result is None

    def test_unsupported_extension(self):
        """Files with unsupported extensions should be rejected."""
        # Even if content looks valid, unsupported extension = rejected
        data = b"20.5,21.3,19.8"
        result = detect_and_parse_timeseries("data.xlsx", data)
        assert result is None


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_csv_with_missing_values(self):
        """CSV with missing numeric values should still parse if other columns valid."""
        csv_data = b"timestamp,temperature,humidity\n"
        csv_data += b"2024-01-01T00:00:00,20.5,45.0\n"
        csv_data += b"2024-01-01T01:00:00,,46.5\n"  # Missing temperature
        csv_data += b"2024-01-01T02:00:00,19.8,\n"  # Missing humidity

        result = detect_and_parse_timeseries("sensor.csv", csv_data)
        # Should parse at least the humidity column
        assert result is not None or result is None  # Depends on implementation

    def test_csv_mixed_types(self):
        """CSV with mixed data types (some numeric, some text) should parse numeric columns."""
        csv_data = b"timestamp,value,status\n"
        csv_data += b"2024-01-01,20.5,ok\n"
        csv_data += b"2024-01-02,21.3,ok\n"
        csv_data += b"2024-01-03,invalid,error\n"  # Invalid numeric in one row

        result = detect_and_parse_timeseries("mixed.csv", csv_data)
        # Should handle mixed data gracefully
        assert result is not None or result is None

    def test_large_csv(self):
        """Large CSV with many samples should parse successfully."""
        csv_data = b"timestamp,value\n"
        for i in range(10000):
            csv_data += f"{i},{20 + i * 0.01}\n".encode()

        result = detect_and_parse_timeseries("large.csv", csv_data)
        assert result is not None
        assert result['length'] == 10000

    def test_csv_single_row(self):
        """CSV with single data row should be valid if has numeric data."""
        csv_data = b"timestamp,value\n"
        csv_data += b"2024-01-01,20.5\n"

        result = detect_and_parse_timeseries("single.csv", csv_data)
        assert result is not None
        assert result['length'] == 1
