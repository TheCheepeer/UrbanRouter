import { MousePointer2, MapPin, Zap, Undo2, Redo2 } from 'lucide-react';

export type ToolMode = 'cursor' | 'vertex' | 'connect';

interface ToolbarProps {
  activeTool: ToolMode;
  setActiveTool: (tool: ToolMode) => void;
  snapToRoad: boolean;
  setSnapToRoad: (snap: boolean) => void;
  distanceKm: number;
  canUndo: boolean;
  canRedo: boolean;
  onUndo: () => void;
  onRedo: () => void;
}

export function Toolbar({ activeTool, setActiveTool, snapToRoad, setSnapToRoad, distanceKm, canUndo, canRedo, onUndo, onRedo }: ToolbarProps) {
  return (
    <div className="absolute top-4 left-1/2 -translate-x-1/2 bg-gray-900/90 backdrop-blur-md text-white px-4 py-2 rounded-xl shadow-2xl border border-gray-700/50 z-20 flex items-center gap-4 pointer-events-auto">
      <div className="flex gap-1">
        <button
          onClick={() => setActiveTool('cursor')}
          title="Cursor / Selecionar"
          className={`p-2 rounded-lg transition-colors ${activeTool === 'cursor' ? 'bg-blue-600 text-white' : 'text-gray-400 hover:text-white hover:bg-gray-800'}`}
        >
          <MousePointer2 size={20} />
        </button>
        <button
          onClick={() => setActiveTool('vertex')}
          title="Ponto de Modal (Estação)"
          className={`p-2 rounded-lg transition-colors ${activeTool === 'vertex' ? 'bg-blue-600 text-white' : 'text-gray-400 hover:text-white hover:bg-gray-800'}`}
        >
          <MapPin size={20} />
        </button>
      </div>

      <div className="w-px h-8 bg-gray-700 mx-2"></div>

      <div className="flex gap-1">
        <button
          onClick={onUndo}
          disabled={!canUndo}
          title="Desfazer (Ctrl+Z)"
          className={`p-2 rounded-lg transition-colors ${canUndo ? 'text-gray-400 hover:text-white hover:bg-gray-800' : 'text-gray-700 cursor-not-allowed'}`}
        >
          <Undo2 size={18} />
        </button>
        <button
          onClick={onRedo}
          disabled={!canRedo}
          title="Refazer (Ctrl+Y)"
          className={`p-2 rounded-lg transition-colors ${canRedo ? 'text-gray-400 hover:text-white hover:bg-gray-800' : 'text-gray-700 cursor-not-allowed'}`}
        >
          <Redo2 size={18} />
        </button>
      </div>

      <div className="w-px h-8 bg-gray-700 mx-2"></div>

      <button
        onClick={() => setSnapToRoad(!snapToRoad)}
        title="Ajustar à rua (Snap to Road)"
        className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${snapToRoad ? 'bg-emerald-600/20 text-emerald-400 border border-emerald-500/30' : 'text-gray-400 hover:bg-gray-800 border border-transparent'}`}
      >
        <Zap size={16} className={snapToRoad ? "fill-emerald-400" : ""} />
        Snap
      </button>

      <div className="w-px h-8 bg-gray-700 mx-2"></div>

      <div className="flex flex-col items-end min-w-[70px]">
        <span className="text-[10px] text-gray-400 uppercase tracking-wider font-bold">Distância</span>
        <span className="text-sm font-mono font-semibold text-blue-400">
          {distanceKm.toFixed(2)} km
        </span>
      </div>
    </div>
  );
}
