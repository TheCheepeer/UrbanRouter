import { useState, useEffect } from "react";
import { useMap } from "react-map-gl/maplibre";

export const MapControls: React.FC<{
    userLocation: [number, number] | null;
}> = ({ userLocation }) => {
    const { current: map } = useMap();
    const [bearing, setBearing] = useState(0);
    const [pitch, setPitch] = useState(0);

    useEffect(() => {
        if (!map) return;
        const updateBearing = () => setBearing(map.getBearing());
        const updatePitch = () => setPitch(map.getPitch());
        updateBearing();
        updatePitch();
        map.on("rotate", updateBearing);
        map.on("pitch", updatePitch);
        return () => {
            map.off("rotate", updateBearing);
            map.off("pitch", updatePitch);
        };
    }, [map]);

    const handleLocate = () => {
        if (!map || !userLocation) return;
        map.flyTo({
            center: [userLocation[1], userLocation[0]],
            zoom: 15,
            duration: 1200,
        });
    };

    const handleCompassClick = () => {
        if (!map) return;
        if (pitch > 0) {
            map.easeTo({ bearing: 0, pitch: 0, duration: 500 });
        } else {
            map.easeTo({ pitch: 60, duration: 500 });
        }
    };

    const btnClass = `
        w-[30px] h-[30px] flex items-center justify-center
        bg-white dark:bg-gray-800
        border border-gray-300 dark:border-gray-600
        text-gray-700 dark:text-gray-200
        hover:bg-gray-100 dark:hover:bg-gray-700
        transition-colors shadow-sm
    `;

    return (
        <div className="absolute bottom-10 right-4 md:bottom-10 md:right-10 z-10 flex flex-col rounded overflow-hidden shadow-md border border-gray-300 dark:border-gray-600 pointer-events-auto">
            <button
                onClick={handleCompassClick}
                title={pitch > 0 ? "Voltar para visão plana" : "Ativar perspectiva 3D"}
                className={btnClass}
            >
                <svg
                    viewBox="0 0 24 24"
                    width="16"
                    height="16"
                    fill="currentColor"
                    style={{
                        transform: `rotate(${-bearing}deg)`,
                        transition: "transform 0.1s ease-out",
                        opacity: pitch > 0 ? 1 : undefined,
                    }}
                >
                    <path d="M12 2L8 10h8L12 2z" />
                    <path d="M12 22l4-8H8l4 8z" opacity={pitch > 0 ? 1 : 0.4} />
                </svg>
            </button>
            <div className="h-px bg-gray-300 dark:bg-gray-600" />
            <button
                onClick={handleLocate}
                disabled={!userLocation}
                title="Ir para minha localização"
                className={`${btnClass} disabled:opacity-40 disabled:cursor-not-allowed`}
            >
                <svg
                    viewBox="0 0 24 24"
                    width="16"
                    height="16"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                >
                    <circle cx="12" cy="12" r="3" />
                    <path d="M12 2v3M12 19v3M2 12h3M19 12h3" />
                </svg>
            </button>
        </div>
    );
};
