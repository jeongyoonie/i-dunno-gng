import { flat } from './1-flat.js';
import { stairs } from './2-stairs.js';
import { estate } from './3-estate.js';
import { carpark } from './4-carpark.js';
import { control } from './5-control.js';
import { door } from './6-door.js';
import { lab } from '../../test/lab.js';

export const chapters = { 1: flat, 2: stairs, 3: estate, 4: carpark, 5: control, 6: door };
if (DEV) chapters[0] = lab;
