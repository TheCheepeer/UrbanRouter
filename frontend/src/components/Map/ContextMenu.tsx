import { useEffect, useRef } from 'react';

export type ContextTargetType = 'vertex' | 'anchor' | 'edge' | 'map';

export interface ContextMenuProps {
  x: number;
  y: number;
  type: ContextTargetType;
  targetId?: string; // ID of the node or edge
  isSharp?: boolean; // Para arestas
  onClose: () => void;
  onAction: (action: string, targetId?: string) => void;
}

export function ContextMenu({ x, y, type, targetId, isSharp, onClose, onAction }: ContextMenuProps) {
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        onClose();
      }
    };
    // Use timeout to prevent immediate close if triggered by context menu event
    setTimeout(() => {
      document.addEventListener('mousedown', handleClickOutside);
    }, 10);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [onClose]);

  // Prevent menu from going off-screen
  const safeX = Math.min(x, window.innerWidth - 180);
  const safeY = Math.min(y, window.innerHeight - 150);

  return (
    <div
      ref={menuRef}
      className="absolute bg-gray-800 border border-gray-700 shadow-xl rounded-md py-1 z-50 text-sm min-w-[160px] text-gray-200"
      style={{ top: safeY, left: safeX }}
      onContextMenu={(e) => e.preventDefault()} // prevent native context menu
    >
      {type === 'vertex' && (
        <>
          <button 
            onClick={() => onAction('connect_to', targetId)} 
            className="w-full text-left px-4 py-2 hover:bg-gray-700 text-blue-400 transition-colors"
          >
            Ligar a...
          </button>
          <button 
            onClick={() => onAction('delete_vertex', targetId)} 
            className="w-full text-left px-4 py-2 hover:bg-gray-700 text-red-400 transition-colors"
          >
            Remover Estação
          </button>
        </>
      )}
      
      {type === 'anchor' && (
        <button 
          onClick={() => onAction('delete_anchor', targetId)} 
          className="w-full text-left px-4 py-2 hover:bg-gray-700 text-red-400 transition-colors"
        >
          Remover Âncora
        </button>
      )}
      
      {type === 'edge' && (
        <>
          <button 
            onClick={() => onAction('add_anchor', targetId)} 
            className="w-full text-left px-4 py-2 hover:bg-gray-700 transition-colors"
          >
            Adicionar Âncora
          </button>
          <button 
            onClick={() => onAction('add_vertex', targetId)} 
            className="w-full text-left px-4 py-2 hover:bg-gray-700 text-blue-400 transition-colors"
          >
            Adicionar Estação
          </button>
          {!isSharp ? (
            <button 
              onClick={() => onAction('make_sharp', targetId)} 
              className="w-full text-left px-4 py-2 hover:bg-gray-700 transition-colors"
            >
              Transformar em Linha Reta
            </button>
          ) : (
            <button 
              onClick={() => onAction('make_snap', targetId)} 
              className="w-full text-left px-4 py-2 hover:bg-gray-700 transition-colors"
            >
              Ajustar à Rua (Snap)
            </button>
          )}
        </>
      )}
      
      {type === 'map' && (
        <div className="px-4 py-2 text-gray-500 italic text-xs">
          Use o botão direito sobre um elemento (linha, estação) para ver opções.
        </div>
      )}
    </div>
  );
}
