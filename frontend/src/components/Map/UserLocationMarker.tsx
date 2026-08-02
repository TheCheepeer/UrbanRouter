import { Marker } from "react-map-gl/maplibre";

interface UserLocationMarkerProps {
    latitude: number | null;
    longitude: number | null;
}

export const UserLocationMarker = ({
    latitude,
    longitude,
}: UserLocationMarkerProps) => {
    // Fail-fast: Se não tem coordenada, não renderiza nada
    if (!latitude || !longitude) return null;

    return (
        <Marker longitude={longitude} latitude={latitude} anchor="center">
            {/* CONTAINER PRINCIPAL */}
            <div
                className="relative flex items-center justify-center w-8 h-8"
                style={{ width: "32px", height: "32px" }}
            >
                {/* Halo Pulsante (Animação de Radar) */}
                <span
                    className="absolute inline-flex h-full w-full rounded-full bg-blue-400 opacity-75 animate-ping"
                    style={{ borderRadius: "50%" }}
                ></span>

                {/* O Ponto Azul Sólido (Usuário) */}
                <div
                    className="relative w-4 h-4 bg-blue-600 rounded-full border-2 border-white shadow-lg"
                    style={{
                        width: "16px",
                        height: "16px",
                        borderRadius: "50%",
                        backgroundColor: "#2563eb",
                        border: "2px solid white",
                    }}
                ></div>
            </div>
        </Marker>
    );
};
