'use client';

import React, { useState, useCallback } from 'react';
import Map, { MapLayerMouseEvent, Marker } from 'react-map-gl';
import maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';

interface Point {
  lat: number;
  lng: number;
}

export default function CollaborativeMap() {
  const [points, setPoints] = useState<Point[]>([]);

  const onMapClick = useCallback((e: MapLayerMouseEvent) => {
    // Extracting coordinates from the click event
    const newPoint = { lat: e.lngLat.lat, lng: e.lngLat.lng };
    setPoints((prev) => [...prev, newPoint]);
    console.log("New vertex added:", newPoint);
  }, []);

  return (
    <div className="w-full h-full relative">
      <Map
        initialViewState={{
          longitude: -46.6333, // São Paulo, Brazil as an example
          latitude: -23.5505,
          zoom: 11
        }}
        mapStyle="https://basemaps.cartocdn.com/gl/positron-gl-style/style.json"
        style={{ width: '100%', height: '100%' }}
        mapLib={maplibregl as any}
        onClick={onMapClick}
        interactiveLayerIds={['map-background']} // Optional, to capture clicks only on the background
      >
        {points.map((pt, index) => (
          <Marker
            key={index}
            longitude={pt.lng}
            latitude={pt.lat}
            color="red"
          />
        ))}
      </Map>
      
      {/* Simple HUD */}
      <div className="absolute top-4 left-4 bg-white p-4 rounded shadow-md z-10 text-black">
        <h2 className="text-lg font-bold mb-2">UrbanRouter</h2>
        <p className="text-sm">Click on the map to add stations (vertices).</p>
        <div className="mt-2 text-xs text-gray-500">
          Total vertices: {points.length}
        </div>
      </div>
    </div>
  );
}
