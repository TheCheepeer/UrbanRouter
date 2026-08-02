import { useState, useCallback, useEffect, useMemo, useRef } from 'react';
import Map, { Marker, Source, Layer } from 'react-map-gl/maplibre';
import type { MapRef } from 'react-map-gl/maplibre';
import maplibregl from 'maplibre-gl';
import type { MapLayerMouseEvent } from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import length from '@turf/length';
import { lineString } from '@turf/helpers';

import { MapControls } from './Controls/MapControls';
import { UserLocationMarker } from './UserLocationMarker';
import { Toolbar } from './Toolbar';
import type { ToolMode } from './Toolbar';
import { CreateProposalSidebar } from '../Proposals/CreateProposalSidebar';
import type { RouteNode } from '../Proposals/CreateProposalSidebar';
import { getRouteBetweenPoints } from '../../services/routing';
import { ContextMenu } from './ContextMenu';
import type { ContextTargetType } from './ContextMenu';

type HistoryState = { ida: RouteNode[], volta: RouteNode[] };

export default function CollaborativeMap() {
  const mapRef = useRef<MapRef>(null);
  const [userLocation, setUserLocation] = useState<[number, number] | null>(null);
  const [locationStatus, setLocationStatus] = useState<'pending' | 'granted' | 'denied' | 'error'>('pending');
  const [darkMode, setDarkMode] = useState(
    window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches
  );

  const [isCreatingMode, setIsCreatingMode] = useState(false);
  const [activeTool, setActiveTool] = useState<ToolMode>('cursor');
  const [snapToRoad, setSnapToRoad] = useState(false);
  const [lineColor, setLineColor] = useState('#3b82f6');
  
  const [direction, setDirection] = useState<'ida' | 'volta'>('ida');
  const [sameReturnRoute, setSameReturnRoute] = useState(true);
  
  const [nodesIda, setNodesIda] = useState<RouteNode[]>([]);
  const [nodesVolta, setNodesVolta] = useState<RouteNode[]>([]);

  // History State
  const [history, setHistory] = useState<HistoryState[]>([]);
  const [historyIndex, setHistoryIndex] = useState(-1);

  // Context Menu State
  const [contextMenu, setContextMenu] = useState<{
    show: boolean;
    x: number;
    y: number;
    type: ContextTargetType;
    targetId?: string;
    isSharp?: boolean;
    lngLat?: { lng: number, lat: number };
  } | null>(null);

  const pushHistory = useCallback((newIda: RouteNode[], newVolta: RouteNode[]) => {
    setHistory(prev => {
      const nextHistory = prev.slice(0, historyIndex + 1);
      nextHistory.push({ ida: [...newIda], volta: [...newVolta] });
      return nextHistory;
    });
    setHistoryIndex(i => i + 1);
    setNodesIda(newIda);
    setNodesVolta(newVolta);
  }, [historyIndex]);

  const onUpdateStationName = useCallback((dir: 'ida' | 'volta', id: string, name: string) => {
    const setNodes = dir === 'ida' ? setNodesIda : setNodesVolta;
    setNodes(prev => prev.map(n => n.id === id ? { ...n, name } : n));
  }, []);

  const onUndo = useCallback(() => {
    if (historyIndex > 0) {
      const prevIndex = historyIndex - 1;
      setHistoryIndex(prevIndex);
      setNodesIda(history[prevIndex].ida);
      setNodesVolta(history[prevIndex].volta);
    }
  }, [history, historyIndex]);

  const onRedo = useCallback(() => {
    if (historyIndex < history.length - 1) {
      const nextIndex = historyIndex + 1;
      setHistoryIndex(nextIndex);
      setNodesIda(history[nextIndex].ida);
      setNodesVolta(history[nextIndex].volta);
    }
  }, [history, historyIndex]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;

      if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === 'z') {
        e.preventDefault();
        onUndo();
      }
      if ((e.ctrlKey || e.metaKey) && (e.key.toLowerCase() === 'y' || (e.shiftKey && e.key.toLowerCase() === 'z'))) {
        e.preventDefault();
        onRedo();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [onUndo, onRedo]);

  const handleStartCreating = () => {
    setIsCreatingMode(true);
    setHistory([{ ida: [], volta: [] }]);
    setHistoryIndex(0);
    setNodesIda([]);
    setNodesVolta([]);
  };

  const handleCancelCreating = () => {
    setIsCreatingMode(false);
    setNodesIda([]);
    setNodesVolta([]);
    setHistory([]);
    setHistoryIndex(-1);
  };

  const fetchPath = async (start: RouteNode, end: RouteNode, isSharp?: boolean) => {
    const shouldBeSharp = isSharp !== undefined ? isSharp : !snapToRoad;
    if (shouldBeSharp) {
      return [[start.lng, start.lat], [end.lng, end.lat]] as [number, number][];
    }
    return await getRouteBetweenPoints({ lng: start.lng, lat: start.lat }, { lng: end.lng, lat: end.lat });
  };

  const buildFeatures = (nodes: RouteNode[]) => {
    if (nodes.length < 2) return { type: 'FeatureCollection', features: [] };
    
    return {
      type: 'FeatureCollection',
      features: nodes.slice(1).map((node, i) => {
        const prevNode = nodes[i];
        const coords = (node.pathFromPrevious && node.pathFromPrevious.length > 0) 
          ? node.pathFromPrevious 
          : [[prevNode.lng, prevNode.lat], [node.lng, node.lat]];
        
        return {
          type: 'Feature',
          properties: { targetNodeId: node.id, isSharp: node.isSharp === true },
          geometry: { type: 'LineString', coordinates: coords }
        };
      })
    };
  };

  const featuresIda = useMemo(() => buildFeatures(nodesIda), [nodesIda]);
  const featuresVolta = useMemo(() => buildFeatures(nodesVolta), [nodesVolta]);

  const buildLineCoords = (nodes: RouteNode[]) => {
    const coords: [number, number][] = [];
    nodes.forEach((node, idx) => {
      if (idx === 0) {
        coords.push([node.lng, node.lat]);
      } else if (node.pathFromPrevious && node.pathFromPrevious.length > 0) {
        coords.push(...node.pathFromPrevious.slice(1));
      } else {
        coords.push([node.lng, node.lat]);
      }
    });
    return coords;
  };

  const distanceIda = useMemo(() => {
    const coords = buildLineCoords(nodesIda);
    if (coords.length < 2) return 0;
    return length(lineString(coords), { units: 'kilometers' });
  }, [nodesIda]);

  const distanceVolta = useMemo(() => {
    const coords = buildLineCoords(nodesVolta);
    if (coords.length < 2) return 0;
    return length(lineString(coords), { units: 'kilometers' });
  }, [nodesVolta]);

  useEffect(() => {
    if (import.meta.env.DEV) console.log("[Geolocation] Iniciando verificação de localização...");
    if (!navigator.geolocation) {
      if (import.meta.env.DEV) console.error("[Geolocation] API não disponível no navegador.");
      setLocationStatus('error');
      return;
    }

    const timeoutLog = setTimeout(() => {
      if (import.meta.env.DEV) console.warn("[Geolocation] ALERTA: O navegador não retornou resposta após 10 segundos.");
    }, 10000);

    if (import.meta.env.DEV) console.log("[Geolocation] Solicitando getCurrentPosition...");
    navigator.geolocation.getCurrentPosition(
      (position) => {
        clearTimeout(timeoutLog);
        if (import.meta.env.DEV) console.log("[Geolocation] Sucesso! Coordenadas recebidas.");
        setUserLocation([position.coords.latitude, position.coords.longitude]);
        setLocationStatus('granted');
      },
      (error) => {
        clearTimeout(timeoutLog);
        if (import.meta.env.DEV) console.error("[Geolocation] Erro reportado pelo navegador:", error.message);
        if (error.code === error.PERMISSION_DENIED) {
          setLocationStatus('denied');
        } else {
          setLocationStatus('error');
        }
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 10000 }
    );
  }, []);

  useEffect(() => {
    const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');
    const handler = (e: MediaQueryListEvent) => setDarkMode(e.matches);
    mediaQuery.addEventListener('change', handler);
    return () => mediaQuery.removeEventListener('change', handler);
  }, []);

  const mapStyle = `https://api.maptiler.com/maps/${darkMode ? 'basic-v2-dark' : 'basic-v2'}/style.json?key=${import.meta.env.VITE_MAPTILER_KEY}`;

  const onMapClick = useCallback(async (e: MapLayerMouseEvent) => {
    setContextMenu(null);

    if (!isCreatingMode || activeTool === 'cursor' || activeTool === 'connect') return;

    const map = mapRef.current?.getMap();
    if (!map) return;

    const currentNodes = direction === 'ida' ? nodesIda : nodesVolta;

    if (activeTool === 'vertex') {
      const newNode: RouteNode = {
        id: Math.random().toString(36).substr(2, 9),
        type: 'vertex',
        lng: e.lngLat.lng,
        lat: e.lngLat.lat,
        isSharp: !snapToRoad
      };

      if (currentNodes.length > 0) {
        const prevNode = currentNodes[currentNodes.length - 1];
        newNode.pathFromPrevious = await fetchPath(prevNode, newNode, newNode.isSharp);
      } else {
        newNode.pathFromPrevious = [];
      }

      const newNodes = [...currentNodes, newNode];
      if (direction === 'ida') pushHistory(newNodes, nodesVolta);
      else pushHistory(nodesIda, newNodes);
    }
  }, [isCreatingMode, activeTool, snapToRoad, direction, nodesIda, nodesVolta, pushHistory]);

  const onMarkerClick = async (e: React.MouseEvent, node: RouteNode) => {
    e.stopPropagation();
    if (activeTool === 'connect') {
      const currentNodes = direction === 'ida' ? nodesIda : nodesVolta;
      if (currentNodes.length > 0) {
        const prevNode = currentNodes[currentNodes.length - 1];
        const newNode: RouteNode = {
          id: Math.random().toString(36).substr(2, 9),
          type: 'vertex',
          lng: node.lng,
          lat: node.lat,
          isSharp: !snapToRoad
        };
        newNode.pathFromPrevious = await fetchPath(prevNode, newNode, newNode.isSharp);
        const newNodes = [...currentNodes, newNode];
        if (direction === 'ida') pushHistory(newNodes, nodesVolta);
        else pushHistory(nodesIda, newNodes);
      }
      setActiveTool('cursor');
    }
  };

  const onMapContextMenu = useCallback((e: MapLayerMouseEvent) => {
    e.preventDefault();
    if (!isCreatingMode) return;
    
    const map = mapRef.current?.getMap();
    if (!map) return;
    
    const bbox = [
      [e.point.x - 8, e.point.y - 8],
      [e.point.x + 8, e.point.y + 8]
    ] as [maplibregl.PointLike, maplibregl.PointLike];
    
    const allFeatures = map.queryRenderedFeatures(bbox);
    const feature = allFeatures.find(f => f.layer.id === 'ida-layer' || f.layer.id === 'volta-layer');
    
    if (feature) {
        const targetNodeId = feature.properties?.targetNodeId;
        const isSharp = feature.properties?.isSharp;
        setContextMenu({
            show: true,
            x: e.point.x,
            y: e.point.y,
            type: 'edge',
            targetId: targetNodeId,
            isSharp: isSharp,
            lngLat: { lng: e.lngLat.lng, lat: e.lngLat.lat }
        });
    } else {
        setContextMenu({
            show: true,
            x: e.point.x,
            y: e.point.y,
            type: 'map'
        });
    }
  }, [isCreatingMode]);

  const onMarkerContextMenu = (e: React.MouseEvent, node: RouteNode) => {
    e.preventDefault();
    e.stopPropagation();
    
    setContextMenu({
        show: true,
        x: e.clientX,
        y: e.clientY,
        type: node.type,
        targetId: node.id
    });
  };

  const handleMarkerDrag = (e: any, node: RouteNode, nodeDirection: 'ida'|'volta') => {
    // Elastic drag: updates state locally without saving to history and draws straight lines
    const setNodes = nodeDirection === 'ida' ? setNodesIda : setNodesVolta;
    const currentNodes = nodeDirection === 'ida' ? nodesIda : nodesVolta;
    const idx = currentNodes.findIndex(n => n.id === node.id);
    if (idx === -1) return;

    const updatedNodes = [...currentNodes];
    updatedNodes[idx] = { ...updatedNodes[idx], lng: e.lngLat.lng, lat: e.lngLat.lat };

    if (idx > 0) {
        updatedNodes[idx].pathFromPrevious = [[updatedNodes[idx-1].lng, updatedNodes[idx-1].lat], [e.lngLat.lng, e.lngLat.lat]];
    }
    if (idx < updatedNodes.length - 1) {
        updatedNodes[idx+1] = { ...updatedNodes[idx+1] };
        updatedNodes[idx+1].pathFromPrevious = [[e.lngLat.lng, e.lngLat.lat], [updatedNodes[idx+1].lng, updatedNodes[idx+1].lat]];
    }

    setNodes(updatedNodes);
  };

  const handleMarkerDragEnd = async (e: any, node: RouteNode, nodeDirection: 'ida'|'volta') => {
    // Restore logic with actual OSRM paths and save to history
    const currentNodes = nodeDirection === 'ida' ? nodesIda : nodesVolta;
    const idx = currentNodes.findIndex(n => n.id === node.id);
    if (idx === -1) return;

    const updatedNodes = [...currentNodes];
    updatedNodes[idx] = { ...updatedNodes[idx], lng: e.lngLat.lng, lat: e.lngLat.lat };

    if (idx > 0) {
        updatedNodes[idx].pathFromPrevious = await fetchPath(updatedNodes[idx-1], updatedNodes[idx], updatedNodes[idx].isSharp);
    }
    if (idx < updatedNodes.length - 1) {
        updatedNodes[idx+1] = { ...updatedNodes[idx+1] };
        updatedNodes[idx+1].pathFromPrevious = await fetchPath(updatedNodes[idx], updatedNodes[idx+1], updatedNodes[idx+1].isSharp);
    }

    if (nodeDirection === 'ida') pushHistory(updatedNodes, nodesVolta);
    else pushHistory(nodesIda, updatedNodes);
  };

  const handleContextAction = async (action: string, targetId?: string) => {
    setContextMenu(null);
    const currentNodes = direction === 'ida' ? nodesIda : nodesVolta;

    if (action === 'delete_vertex' || action === 'delete_anchor') {
        const idx = currentNodes.findIndex(n => n.id === targetId);
        if (idx !== -1) {
            const newNodes = [...currentNodes];
            newNodes.splice(idx, 1);
            if (idx < newNodes.length && idx > 0) {
                newNodes[idx].pathFromPrevious = await fetchPath(newNodes[idx-1], newNodes[idx], newNodes[idx].isSharp);
            } else if (idx === 0 && newNodes.length > 0) {
                newNodes[0].pathFromPrevious = [];
            }
            if (direction === 'ida') pushHistory(newNodes, nodesVolta);
            else pushHistory(nodesIda, newNodes);
        }
    } else if (action === 'make_sharp') {
        const idx = currentNodes.findIndex(n => n.id === targetId);
        if (idx > 0) {
            const newNodes = [...currentNodes];
            newNodes[idx] = { ...newNodes[idx], isSharp: true };
            newNodes[idx].pathFromPrevious = await fetchPath(newNodes[idx-1], newNodes[idx], true);
            if (direction === 'ida') pushHistory(newNodes, nodesVolta);
            else pushHistory(nodesIda, newNodes);
        }
    } else if (action === 'make_snap') {
        const idx = currentNodes.findIndex(n => n.id === targetId);
        if (idx > 0) {
            const newNodes = [...currentNodes];
            newNodes[idx] = { ...newNodes[idx], isSharp: false };
            newNodes[idx].pathFromPrevious = await fetchPath(newNodes[idx-1], newNodes[idx], false);
            if (direction === 'ida') pushHistory(newNodes, nodesVolta);
            else pushHistory(nodesIda, newNodes);
        }
    } else if ((action === 'add_anchor' || action === 'add_vertex') && contextMenu?.lngLat) {
        const idx = currentNodes.findIndex(n => n.id === targetId);
        if (idx > 0) {
            const newNode: RouteNode = {
                id: Math.random().toString(36).substr(2, 9),
                type: action === 'add_anchor' ? 'anchor' : 'vertex',
                lng: contextMenu.lngLat.lng,
                lat: contextMenu.lngLat.lat,
                isSharp: currentNodes[idx].isSharp
            };
            
            const prevNode = currentNodes[idx - 1];
            newNode.pathFromPrevious = await fetchPath(prevNode, newNode, newNode.isSharp);
            
            const updatedNextNode = { ...currentNodes[idx] };
            updatedNextNode.pathFromPrevious = await fetchPath(newNode, updatedNextNode, updatedNextNode.isSharp);
            
            const newNodes = [
                ...currentNodes.slice(0, idx),
                newNode,
                updatedNextNode,
                ...currentNodes.slice(idx + 1)
            ];
            
            if (direction === 'ida') pushHistory(newNodes, nodesVolta);
            else pushHistory(nodesIda, newNodes);
        }
    } else if (action === 'connect_to') {
        setActiveTool('connect');
    }
  };

  const handlePublish = (proposal: any) => {
    console.log("Proposal Published:", proposal);
    alert("Proposta enviada com sucesso! Veja o console para detalhes.");
    handleCancelCreating();
  };

  if (locationStatus === 'pending') {
    return (
      <div className="w-full h-full flex flex-col items-center justify-center bg-gray-900 text-white">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-blue-500 mb-4"></div>
        <h2 className="text-xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-blue-400 to-indigo-400">
          Aguardando Localização...
        </h2>
        <p className="text-gray-400 mt-2 text-sm">Se demorar muito, verifique as permissões de localização do navegador.</p>
      </div>
    );
  }

  if (locationStatus === 'denied' || locationStatus === 'error') {
    return (
      <div className="w-full h-full flex flex-col items-center justify-center bg-gray-900 text-white p-6">
        <h2 className="text-2xl font-bold text-red-400 mb-4">Localização Necessária</h2>
        <p className="text-gray-400 mb-6 text-center max-w-md">
          Não conseguimos acessar sua localização. Verifique as configurações do Windows e do Navegador e tente novamente.
        </p>
        <button onClick={() => window.location.reload()} className="px-6 py-2 bg-blue-600 hover:bg-blue-700 rounded-lg transition-colors font-semibold">
          Tentar Novamente
        </button>
      </div>
    );
  }

  return (
    <div className="w-full h-full relative bg-gray-900">
      <Map
        ref={mapRef}
        mapLib={maplibregl}
        initialViewState={{
          longitude: userLocation![1],
          latitude: userLocation![0],
          zoom: 15,
          bearing: 0,
          pitch: 0,
        }}
        mapStyle={mapStyle}
        style={{ width: '100%', height: '100%' }}
        onClick={onMapClick}
        onContextMenu={onMapContextMenu}
        maxPitch={60}
        attributionControl={false}
        cursor={activeTool === 'connect' ? 'crosshair' : (isCreatingMode && activeTool !== 'cursor' ? 'crosshair' : 'grab')}
        dragPan={activeTool === 'cursor' || !isCreatingMode}
      >
        <MapControls userLocation={userLocation} />
        <UserLocationMarker latitude={userLocation![0]} longitude={userLocation![1]} />

        {/* Ida Line */}
        {featuresIda.features.length > 0 && (
          <Source id="ida-line" type="geojson" data={featuresIda as any}>
            <Layer 
              id="ida-layer" 
              type="line" 
              paint={{
                'line-color': lineColor,
                'line-width': 6,
                'line-opacity': direction === 'ida' ? 1 : 0.4
              }} 
            />
          </Source>
        )}

        {/* Volta Line */}
        {featuresVolta.features.length > 0 && (
          <Source id="volta-line" type="geojson" data={featuresVolta as any}>
            <Layer 
              id="volta-layer" 
              type="line" 
              paint={{
                'line-color': lineColor,
                'line-width': 6,
                'line-opacity': direction === 'volta' ? 1 : 0.4
              }} 
            />
          </Source>
        )}

        {/* Nodes Markers (Ida) */}
        {nodesIda.map((node) => {
          const stIndex = node.type === 'vertex' ? nodesIda.filter(n => n.type === 'vertex').findIndex(n => n.id === node.id) + 1 : 0;
          return (
            <Marker 
              key={node.id} 
              longitude={node.lng} 
              latitude={node.lat} 
              anchor="center"
              draggable={activeTool === 'cursor'}
              onDrag={(e) => handleMarkerDrag(e, node, 'ida')}
              onDragEnd={(e) => handleMarkerDragEnd(e, node, 'ida')}
            >
              <div 
                className="relative group flex flex-col items-center"
              >
                <div 
                  onClick={(e) => onMarkerClick(e, node)}
                  onContextMenu={(e) => onMarkerContextMenu(e, node)}
                  className={`rounded-full border-2 border-white shadow-md cursor-pointer ${
                    node.type === 'vertex' ? 'w-5 h-5' : 'w-3 h-3'
                  } ${direction !== 'ida' && 'opacity-40'} ${activeTool === 'connect' && 'hover:scale-125 transition-transform ring-4 ring-blue-500/50'}`} 
                  style={{ backgroundColor: lineColor }}
                />
                {node.type === 'vertex' && direction === 'ida' && (
                  <div className="absolute top-6 whitespace-nowrap bg-gray-900/90 text-white text-[10px] font-bold px-1.5 py-0.5 rounded shadow-lg pointer-events-none border border-gray-700">
                    {node.name !== undefined ? node.name : `Estação ${stIndex}`}
                  </div>
                )}
              </div>
            </Marker>
          );
        })}

        {/* Nodes Markers (Volta) */}
        {nodesVolta.map((node) => {
          const stIndex = node.type === 'vertex' ? nodesVolta.filter(n => n.type === 'vertex').findIndex(n => n.id === node.id) + 1 : 0;
          return (
            <Marker 
              key={node.id} 
              longitude={node.lng} 
              latitude={node.lat} 
              anchor="center"
              draggable={activeTool === 'cursor'}
              onDrag={(e) => handleMarkerDrag(e, node, 'volta')}
              onDragEnd={(e) => handleMarkerDragEnd(e, node, 'volta')}
            >
              <div 
                className="relative group flex flex-col items-center"
              >
                <div 
                  onClick={(e) => onMarkerClick(e, node)}
                  onContextMenu={(e) => onMarkerContextMenu(e, node)}
                  className={`rounded-full border-2 border-white shadow-md cursor-pointer ${
                    node.type === 'vertex' ? 'w-5 h-5' : 'w-3 h-3'
                  } ${direction !== 'volta' && 'opacity-40'} ${activeTool === 'connect' && 'hover:scale-125 transition-transform ring-4 ring-emerald-500/50'}`} 
                  style={{ backgroundColor: lineColor }}
                />
                {node.type === 'vertex' && direction === 'volta' && (
                  <div className="absolute top-6 whitespace-nowrap bg-gray-900/90 text-white text-[10px] font-bold px-1.5 py-0.5 rounded shadow-lg pointer-events-none border border-gray-700">
                    {node.name !== undefined ? node.name : `Estação ${stIndex}`}
                  </div>
                )}
              </div>
            </Marker>
          );
        })}
      </Map>

      {contextMenu?.show && (
        <ContextMenu 
          x={contextMenu.x} 
          y={contextMenu.y} 
          type={contextMenu.type} 
          targetId={contextMenu.targetId}
          isSharp={contextMenu.isSharp}
          onClose={() => setContextMenu(null)}
          onAction={handleContextAction}
        />
      )}
      
      {!isCreatingMode ? (
        <div className="absolute top-4 left-1/2 -translate-x-1/2 z-20 pointer-events-auto">
          <button 
            onClick={handleStartCreating}
            className="bg-blue-600 hover:bg-blue-700 text-white px-6 py-3 rounded-full font-bold shadow-xl transition-transform hover:scale-105 flex items-center gap-2"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 4v16m8-8H4"></path></svg>
            Criar Nova Linha
          </button>
        </div>
      ) : (
        <>
          <Toolbar 
            activeTool={activeTool}
            setActiveTool={setActiveTool}
            snapToRoad={snapToRoad}
            setSnapToRoad={setSnapToRoad}
            distanceKm={direction === 'ida' ? distanceIda : distanceVolta}
            canUndo={historyIndex > 0}
            canRedo={historyIndex < history.length - 1}
            onUndo={onUndo}
            onRedo={onRedo}
          />
          <CreateProposalSidebar 
            direction={direction}
            setDirection={setDirection}
            sameReturnRoute={sameReturnRoute}
            setSameReturnRoute={setSameReturnRoute}
            stationsIda={nodesIda.filter(n => n.type === 'vertex')}
            stationsVolta={nodesVolta.filter(n => n.type === 'vertex')}
            onPublish={handlePublish}
            onCancel={handleCancelCreating}
            onUpdateStationName={onUpdateStationName}
            lineColor={lineColor}
            setLineColor={setLineColor}
          />
        </>
      )}
    </div>
  );
}
