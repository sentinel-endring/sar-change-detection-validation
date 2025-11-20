# Ground Truth Data

Place your ground truth GeoJSON files in this directory.

## File Format

Ground truth files should be in GeoJSON format with the following structure:

```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "geometry": {
        "type": "Point",
        "coordinates": [longitude, latitude]
      },
      "properties": {
        "startDato": "MM/DD/YYYY HH:MM:SS",
        "sluttDato": "MM/DD/YYYY HH:MM:SS",
        "description": "Optional description of the construction site"
      }
    }
  ]
}
```

## Required Fields

- `geometry.coordinates`: [longitude, latitude] in WGS84 (EPSG:4326)
- `startDato`: Construction start date in format "MM/DD/YYYY HH:MM:SS"
- `sluttDato`: Construction end date in format "MM/DD/YYYY HH:MM:SS"
- `description` (optional): Human-readable description of the site

## Notes

- Coordinates must be in WGS84 (EPSG:4326)
- The validation framework will reproject to UTM automatically
- Date format must match exactly: "MM/DD/YYYY HH:MM:SS"
- Points should represent the center of the construction site
- Validation will test multiple buffer sizes around each point (10m to 30m)

