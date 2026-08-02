/**
 * OSRM (Open Source Routing Machine) Service
 * Utiliza o servidor público e gratuito do OSRM para encontrar a rua conectando dois pontos.
 */

export interface Point {
    lng: number;
    lat: number;
}

/**
 * Busca o trajeto real (ajustado à rua) entre dois pontos.
 * Retorna um array de coordenadas [lng, lat] que formam a linha.
 */
export async function getRouteBetweenPoints(start: Point, end: Point): Promise<[number, number][]> {
    try {
        const url = `https://router.project-osrm.org/route/v1/driving/${start.lng},${start.lat};${end.lng},${end.lat}?geometries=geojson&overview=full`;
        const response = await fetch(url);
        
        if (!response.ok) {
            console.error("OSRM falhou:", response.statusText);
            // Fallback para linha reta em caso de erro da API
            return [[start.lng, start.lat], [end.lng, end.lat]];
        }
        
        const data = await response.json();
        
        if (data.code !== 'Ok' || !data.routes || data.routes.length === 0) {
            return [[start.lng, start.lat], [end.lng, end.lat]];
        }
        
        // A geometria é um GeoJSON LineString (array de [lng, lat])
        return data.routes[0].geometry.coordinates;
    } catch (error) {
        console.error("Erro ao conectar no OSRM:", error);
        return [[start.lng, start.lat], [end.lng, end.lat]];
    }
}
