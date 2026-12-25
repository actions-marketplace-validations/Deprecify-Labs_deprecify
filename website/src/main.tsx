import { hydrateRoot } from 'react-dom/client';
import { App } from './App.tsx';
import './site.css';

const path = location.pathname.replace(/(.)\/$/, '$1').replace(/\.html$/, '').replace(/^\/index$/, '/');
const { built = '' } = document.documentElement.dataset;
hydrateRoot(document.getElementById('root')!, <App path={path} built={built} />);
