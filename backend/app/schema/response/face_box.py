from pydantic import BaseModel


class FaceBox(BaseModel):
    """A face on a photo: (x1, y1) is its top-left corner and (x2, y2) its
    bottom-right one, as fractions of the photo turned upright, so they fit
    every size it is served at."""

    x1: float
    y1: float
    x2: float
    y2: float


class MemberFaceBox(FaceBox):
    is_me: bool
