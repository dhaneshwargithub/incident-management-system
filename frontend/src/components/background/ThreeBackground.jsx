import React from 'react';

const ThreeBackground = () => {
  return (
    <div 
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: -1,
        pointerEvents: 'none',
        background: 'inherit'
      }}
    />
  );
};

export default ThreeBackground;
