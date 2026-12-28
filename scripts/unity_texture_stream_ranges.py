"""Pure validation helpers for Unity Texture2D external stream byte ranges."""


def classify_stream_range(offset, size, container_size):
    """Classify [offset, offset+size) without reading or allocating payload bytes."""
    if not isinstance(offset, int) or isinstance(offset, bool):
        return "invalid_offset_type"
    if not isinstance(size, int) or isinstance(size, bool):
        return "invalid_size_type"
    if offset < 0:
        return "invalid_negative_offset"
    if size < 0:
        return "invalid_negative_size"
    if size == 0:
        return "zero_size"
    if container_size is None:
        return "unknown_length"
    if not isinstance(container_size, int) or isinstance(container_size, bool) or container_size < 0:
        return "invalid_container_size"
    # Subtraction form avoids relying on an unchecked end calculation in
    # implementations with bounded integer arithmetic.
    if offset > container_size or size > container_size - offset:
        return "out_of_bounds"
    return "valid_range"
