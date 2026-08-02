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
        const coords: [number, number][] = data.routes[0].geometry.coordinates;
        
        if (coords.length > 0) {
            const firstCoord = coords[0];
            const lastCoord = coords[coords.length - 1];
            
            // Injeta o ponto inicial exato se o OSRM tiver começado um pouco distante (snap)
            if (Math.abs(firstCoord[0] - start.lng) > 0.00001 || Math.abs(firstCoord[1] - start.lat) > 0.00001) {
                coords.unshift([start.lng, start.lat]);
            }
            // Injeta o ponto final exato se o OSRM tiver terminado um pouco distante
            if (Math.abs(lastCoord[0] - end.lng) > 0.00001 || Math.abs(lastCoord[1] - end.lat) > 0.00001) {
                coords.push([end.lng, end.lat]);
            }
        }
        return coords;
    } catch (error) {
        console.error("Erro ao conectar no OSRM:", error);
        return [[start.lng, start.lat], [end.lng, end.lat]];
    }
}
