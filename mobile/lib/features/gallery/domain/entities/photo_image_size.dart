/// Which stored copy of a photo to fetch.
///
/// The backend serves these as `?size=` on the photo image endpoint and keeps
/// them as separate objects, so they are cached under separate keys too:
/// `thumb` (480 px) for grids and covers, `medium` (1600 px) for viewing one
/// photo, `original` only for an explicit download.
enum PhotoImageSize { thumb, medium, original }
