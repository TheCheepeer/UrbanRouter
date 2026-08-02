# Frontend Documentation

The frontend of UrbanRouter is a modern, responsive single-page web application (SPA) built with **Vite**, **React**, and **TypeScript**.

## Core Technologies

- **Vite & React:** For blazing fast Hot Module Replacement (HMR) and component-based UI without Server-Side Rendering (SSR) conflicts.
- **TailwindCSS (v4.3):** For utility-first, highly customizable styling.
- **MapLibre GL JS (v5) & react-map-gl:** For rendering vector maps and handling geospatial interactions. Downgraded to v5 to maintain strict compatibility with `react-map-gl`'s default exports.
- **Axios:** For making HTTP requests to the backend API.

## Directory Structure

```text
frontend/
├── src/
│   ├── components/         # Reusable React components
│   │   ├── Map/            # Core map implementation, markers, and UI controls
│   ├── App.tsx             # Root component
│   └── main.tsx            # Vite entry point
├── vite.config.ts          # Vite bundler and HMR configuration (polling enabled for Windows Docker)
└── package.json            # Node.js dependencies
```

## Interactive Map Component

The core of the frontend is the interactive map, located at `src/components/Map/Map.tsx`.
It leverages `react-map-gl` as a React wrapper around `maplibre-gl`.

### Key Features:
- **Dynamic Themes:** Uses `window.matchMedia` to listen to the user's OS preference (`prefers-color-scheme`) and dynamically switches the MapTiler layer between `basic-v2` and `basic-v2-dark` on the fly without page reloads.
- **Live Geolocation:** Uses `navigator.geolocation.getCurrentPosition` to fetch the user's initial location and fallback logic to gracefully handle Windows/Browser permissions deadlocks.
- **Graceful Degradation:** Requires GPS access upfront via a polished full-screen prompt (`locationStatus` states).
- **Undo/Redo History:** Implements a state-based snapshot history stack for complete action reversibility (`Ctrl+Z`, `Ctrl+Y`), seamlessly restoring the entire map layout without server strain.
- **Advanced Edge Control:** Renders polylines as segmented `FeatureCollection` sources, allowing precise target detection (`targetNodeId`) via MapLibre's `queryRenderedFeatures`. This enables explicit overriding of Snap/Sharp constraints per segment via Context Menus, and precise anchor injection mid-segment.
- **Elastic Dragging:** Handles real-time elastic line drawing during vertex/anchor dragging (`onDrag`), and only resolves the complex OSRM snap-to-road pathing on `onDragEnd` to prevent API overloading.

## Communicating with the Backend

By default, the Vite dev server runs on port `5173`. However, the Nginx reverse proxy unifies the access point on port `80`.
Frontend requests to the backend should be directed to `/api/` (which Nginx will route internally to the FastAPI containers). This completely avoids CORS issues.

## Environment Variables

Vite is strict about injecting environment variables. They must be prefixed with `VITE_` (e.g. `VITE_MAPTILER_KEY`). 
When developing locally using Docker Compose, make sure there is a `.env` file explicitly placed inside the `frontend/` directory so the Vite builder can read it during HMR.
