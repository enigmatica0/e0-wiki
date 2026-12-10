/* TC2Viewer: 3D views of Minecraft 1.2.5-style blocks and multiblock structures, with three.js.
 *
 * Standalone: no MediaWiki, no jQuery. The page provides three.js (window.THREE, r128) and tells the viewer where
 * textures and icons are. See widget/README.md for the data formats.
 *
 *   TC2Viewer.block(element, model, options)                 one block, turning slowly
 *   TC2Viewer.structure(element, structure, models, options)  a structure: drag to turn, wheel to zoom, layer
 *                                                            stepping, repeated sections, alternatives, parts list
 *   options: { textureUrl: function (sheetFile) -> URL,     e.g. "blocks.png" -> ".../blocks.png" (required)
 *              iconUrl: function (blockName) -> URL or null (parts list icons; names are shown without it) }
 *
 * Models (one per block name): { boxes: [box...], cullSame?, connected?: {sheet, base}, translucent? }
 *   box: { from: [x,y,z], to: [x,y,z] (0..16), faces: { up|down|north|south|west|east: tile } } with tile = an index
 *   into a 16x16 atlas ("blocks.png") or { sheet: "name", index: n }; or an entity-model box
 *   { from, to, texture: "file.png", texsize: [w, h], uv: [u, v] }. Optional per box: tint "RRGGBB", shade false.
 *   cullSame: faces towards a neighbour of the same block are left out (glass).
 *   connected: the faces take tile base + mask from that sheet, mask = which of the face's texture edges (1 up,
 *   2 right, 4 down, 8 left) touch the same block (connected textures, as Minecraft draws them).
 *   translucent: drawn after the opaque blocks without writing depth.
 */
( function ( root ) {
	'use strict';
	var SHADE = { up: 1.0, down: 0.5, north: 0.8, south: 0.8, west: 0.6, east: 0.6 };
	var DIRS = { up: [ 0, 1, 0 ], down: [ 0, -1, 0 ], north: [ 0, 0, -1 ], south: [ 0, 0, 1 ], west: [ -1, 0, 0 ], east: [ 1, 0, 0 ] };
	// per face: the world directions of its texture's up, right, down and left edges (as atlasUV maps the texture)
	var EDGES = {
		up: [ [ 0, 0, -1 ], [ 1, 0, 0 ], [ 0, 0, 1 ], [ -1, 0, 0 ] ],
		down: [ [ 0, 0, 1 ], [ 1, 0, 0 ], [ 0, 0, -1 ], [ -1, 0, 0 ] ],
		north: [ [ 0, 1, 0 ], [ -1, 0, 0 ], [ 0, -1, 0 ], [ 1, 0, 0 ] ],
		south: [ [ 0, 1, 0 ], [ 1, 0, 0 ], [ 0, -1, 0 ], [ -1, 0, 0 ] ],
		west: [ [ 0, 1, 0 ], [ 0, 0, 1 ], [ 0, -1, 0 ], [ 0, 0, -1 ] ],
		east: [ [ 0, 1, 0 ], [ 0, 0, -1 ], [ 0, -1, 0 ], [ 0, 0, 1 ] ]
	};
	var CYCLE_MS = 1500;

	function quad( f, t, face ) {
		var x1 = f[ 0 ], y1 = f[ 1 ], z1 = f[ 2 ], x2 = t[ 0 ], y2 = t[ 1 ], z2 = t[ 2 ];
		return {
			up: [ [ x1, y2, z1 ], [ x2, y2, z1 ], [ x2, y2, z2 ], [ x1, y2, z2 ] ],
			down: [ [ x1, y1, z2 ], [ x2, y1, z2 ], [ x2, y1, z1 ], [ x1, y1, z1 ] ],
			north: [ [ x2, y2, z1 ], [ x1, y2, z1 ], [ x1, y1, z1 ], [ x2, y1, z1 ] ],
			south: [ [ x1, y2, z2 ], [ x2, y2, z2 ], [ x2, y1, z2 ], [ x1, y1, z2 ] ],
			west: [ [ x1, y2, z1 ], [ x1, y2, z2 ], [ x1, y1, z2 ], [ x1, y1, z1 ] ],
			east: [ [ x2, y2, z2 ], [ x2, y2, z1 ], [ x2, y1, z1 ], [ x2, y1, z2 ] ]
		}[ face ];
	}

	// [sheet file, u1, v1, u2, v2, texW, texH] in pixels
	function atlasUV( face, f, t, ref ) {
		var sheet = 'blocks.png', idx = ref;
		if ( typeof ref === 'object' ) { sheet = ref.sheet + '.png'; idx = ref.index; }
		var ox = idx % 16 * 16, oy = Math.floor( idx / 16 ) * 16;
		var x1 = f[ 0 ], y1 = f[ 1 ], z1 = f[ 2 ], x2 = t[ 0 ], y2 = t[ 1 ], z2 = t[ 2 ];
		var r = {
			up: [ x1, z1, x2, z2 ], down: [ x1, 16 - z2, x2, 16 - z1 ],
			north: [ 16 - x2, 16 - y2, 16 - x1, 16 - y1 ], south: [ x1, 16 - y2, x2, 16 - y1 ],
			west: [ z1, 16 - y2, z2, 16 - y1 ], east: [ 16 - z2, 16 - y2, 16 - z1, 16 - y1 ]
		}[ face ];
		return [ sheet, ox + r[ 0 ], oy + r[ 1 ], ox + r[ 2 ], oy + r[ 3 ], 256, 256 ];
	}

	function modelUV( face, f, t, box ) {
		var u = box.uv[ 0 ], v = box.uv[ 1 ];
		var dx = Math.abs( t[ 0 ] - f[ 0 ] ), dy = Math.abs( t[ 1 ] - f[ 1 ] ), dz = Math.abs( t[ 2 ] - f[ 2 ] );
		var r = {
			up: [ u + dz, v, u + dz + dx, v + dz ],
			down: [ u + dz + dx, v, u + dz + 2 * dx, v + dz ],
			north: [ u + dz, v + dz, u + dz + dx, v + dz + dy ],
			east: [ u, v + dz, u + dz, v + dz + dy ],
			south: [ u + 2 * dz + dx, v + dz, u + 2 * dz + 2 * dx, v + dz + dy ],
			west: [ u + dz + dx, v + dz, u + 2 * dz + dx, v + dz + dy ]
		}[ face ];
		var ts = box.texsize || [ 64, 32 ];
		return [ box.texture, r[ 0 ], r[ 1 ], r[ 2 ], r[ 3 ], ts[ 0 ], ts[ 1 ] ];
	}

	function Textures( textureUrl ) {
		var cache = {};
		this.get = function ( file ) {
			if ( !cache[ file ] ) {
				cache[ file ] = new Promise( function ( resolve ) {
					new THREE.TextureLoader().load( textureUrl( file ), function ( t ) {
						t.magFilter = THREE.NearestFilter;
						t.minFilter = THREE.NearestFilter;
						t.flipY = false;
						resolve( t );
					}, undefined, function () { resolve( null ); } );
				} );
			}
			return cache[ file ];
		};
	}

	/* Meshes of one block. at: [x, y, z] in blocks; neighbour(dx, dy, dz): the block name next to it, or null. */
	function buildBlock( model, textures, at, name, neighbour ) {
		var group = new THREE.Group(), pending = [];
		model.boxes.forEach( function ( box ) {
			Object.keys( SHADE ).forEach( function ( face ) {
				var src, ref;
				if ( model.cullSame && name && neighbour && neighbour.apply( null, DIRS[ face ] ) === name ) { return; }
				if ( box.faces ) {
					ref = box.faces[ face ];
					if ( ref === undefined || ref === null ) { return; }
					if ( model.connected && neighbour ) {
						var mask = 0;
						EDGES[ face ].forEach( function ( d, bit ) {
							if ( neighbour( d[ 0 ], d[ 1 ], d[ 2 ] ) === name ) { mask |= 1 << bit; }
						} );
						ref = { sheet: model.connected.sheet, index: model.connected.base + mask };
					}
					src = atlasUV( face, box.from, box.to, ref );
				} else {
					src = modelUV( face, box.from, box.to, box );
				}
				var q = quad( box.from, box.to, face ), pos = [], uv = [];
				var uvs = [ [ src[ 1 ], src[ 2 ] ], [ src[ 3 ], src[ 2 ] ], [ src[ 3 ], src[ 4 ] ], [ src[ 1 ], src[ 4 ] ] ];
				[ 0, 1, 2, 0, 2, 3 ].forEach( function ( i ) {
					pos.push( q[ i ][ 0 ] - 8 + at[ 0 ] * 16, q[ i ][ 1 ] - 8 + at[ 1 ] * 16, q[ i ][ 2 ] - 8 + at[ 2 ] * 16 );
					uv.push( uvs[ i ][ 0 ] / src[ 5 ], uvs[ i ][ 1 ] / src[ 6 ] );
				} );
				var g = new THREE.BufferGeometry();
				g.setAttribute( 'position', new THREE.Float32BufferAttribute( pos, 3 ) );
				g.setAttribute( 'uv', new THREE.Float32BufferAttribute( uv, 2 ) );
				var s = box.shade === false ? 1 : SHADE[ face ];
				var tint = box.tint ? new THREE.Color( '#' + box.tint ) : new THREE.Color( 1, 1, 1 );
				pending.push( textures.get( src[ 0 ] ).then( function ( tex ) {
					if ( !tex ) { return; }
					var m = new THREE.MeshBasicMaterial( {
						map: tex, color: tint.clone().multiplyScalar( s ), transparent: true,
						alphaTest: model.translucent ? 0.01 : 0.1, side: THREE.DoubleSide,
						depthWrite: !model.translucent
					} );
					var mesh = new THREE.Mesh( g, m );
					mesh.renderOrder = model.translucent ? 1 : 0;
					group.add( mesh );
				} ) );
			} );
		} );
		return Promise.all( pending ).then( function () { return group; } );
	}

	/* A canvas with a perspective camera orbiting a centre: drag turns, wheel zooms (pinch on touch). */
	function Stage( el, size, opts ) {
		var self = this;
		this.renderer = new THREE.WebGLRenderer( { antialias: true, alpha: true } );
		this.renderer.setPixelRatio( window.devicePixelRatio || 1 );
		this.renderer.setSize( size[ 0 ], size[ 1 ] );
		this.canvas = this.renderer.domElement;
		this.canvas.style.display = 'block';
		this.canvas.style.touchAction = 'none';
		el.appendChild( this.canvas );
		this.scene = new THREE.Scene();
		this.camera = new THREE.PerspectiveCamera( 35, size[ 0 ] / size[ 1 ], 1, 5000 );
		this.yaw = opts.yaw === undefined ? -0.6 : opts.yaw;
		this.pitch = opts.pitch === undefined ? 0.45 : opts.pitch;
		this.distance = opts.distance || 60;
		this.center = new THREE.Vector3();
		this.autoRotate = !!opts.autoRotate;
		var drag = null;
		this.canvas.addEventListener( 'pointerdown', function ( e ) {
			drag = { x: e.clientX, y: e.clientY };
			self.autoRotate = false;
			self.canvas.setPointerCapture( e.pointerId );
		} );
		this.canvas.addEventListener( 'pointermove', function ( e ) {
			var r = self.canvas.getBoundingClientRect();
			self.mouse = { x: ( e.clientX - r.left ) / r.width * 2 - 1, y: -( e.clientY - r.top ) / r.height * 2 + 1, px: e.clientX - r.left, py: e.clientY - r.top };
			if ( !drag ) { return; }
			self.yaw -= ( e.clientX - drag.x ) * 0.01;
			self.pitch = Math.max( -1.5, Math.min( 1.5, self.pitch + ( e.clientY - drag.y ) * 0.01 ) );
			drag = { x: e.clientX, y: e.clientY };
		} );
		this.canvas.addEventListener( 'pointerup', function () { drag = null; } );
		this.canvas.addEventListener( 'pointerleave', function () { self.mouse = null; } );
		this.canvas.addEventListener( 'wheel', function ( e ) {
			e.preventDefault();
			self.distance = Math.max( self.minDistance || 10, Math.min( self.maxDistance || 2000, self.distance * Math.pow( 1.0015, e.deltaY ) ) );
		}, { passive: false } );
	}
	Stage.prototype.render = function () {
		if ( this.autoRotate ) { this.yaw += 0.006; }
		var c = Math.cos( this.pitch );
		this.camera.position.set( this.center.x + this.distance * c * Math.sin( this.yaw ), this.center.y + this.distance * Math.sin( this.pitch ),
			this.center.z + this.distance * c * Math.cos( this.yaw ) );
		this.camera.lookAt( this.center );
		this.renderer.render( this.scene, this.camera );
	};
	Stage.prototype.alive = function () {
		if ( document.body.contains( this.canvas ) ) { return true; }
		this.renderer.dispose();
		return false;
	};

	function block( el, model, opts ) {
		var stage = new Stage( el, [ el.clientWidth || 240, el.clientHeight || 240 ], { autoRotate: true, distance: 42 } );
		stage.minDistance = 20;
		stage.maxDistance = 80;
		buildBlock( model, new Textures( opts.textureUrl ), [ 0, 0, 0 ] ).then( function ( g ) { stage.scene.add( g ); } );
		( function loop() {
			if ( !stage.alive() ) { return; }
			stage.render();
			requestAnimationFrame( loop );
		}() );
		return stage;
	}

	function h( tag, cls, text ) {
		var e = document.createElement( tag );
		if ( cls ) { e.className = cls; }
		if ( text !== undefined ) { e.textContent = text; }
		return e;
	}

	/* structure: { name, layers: [{rows: [...], repeat?: [min, max]}] (bottom to top, rows back to front),
	 *   key: { "C": { blocks: [name...], note? } }, uniform?: "chars", research? } */
	function structure( el, def, models, opts ) {
		var textures = new Textures( opts.textureUrl );
		var minRep = 1, maxRep = 1;
		def.layers.forEach( function ( l ) {
			if ( l.repeat ) { minRep = Math.max( minRep, l.repeat[ 0 ] ); maxRep = Math.max( maxRep, l.repeat[ 1 ] ); }
		} );
		var state = { repeats: Math.max( minRep, Math.min( maxRep, 2 ) ), layer: -1, cycle: -1 };
		el.classList.add( 'tc2-structure-viewer' );
		var box = h( 'div', 'tc2sv-view' );
		box.style.position = 'relative';
		el.appendChild( box );
		var w = el.clientWidth || 320, ht = Math.round( w * 0.75 );
		var stage = new Stage( box, [ w, ht ], {} );
		var tip = h( 'div', 'tc2sv-tip' );
		tip.style.cssText = 'position:absolute;pointer-events:none;display:none;background:rgba(16,0,16,.92);color:#fff;' +
			'border:1px solid #5000a0;padding:3px 6px;font-size:12px;white-space:pre;z-index:2';
		box.appendChild( tip );
		var bar = h( 'div', 'tc2sv-bar' );
		var layerBtn = h( 'button', 'tc2sv-layer' );
		layerBtn.type = 'button';
		bar.appendChild( layerBtn );
		var minus, plus, secLabel;
		if ( maxRep > 1 || minRep !== 1 ) {
			secLabel = h( 'span', 'tc2sv-sections' );
			minus = h( 'button', null, '−' );
			plus = h( 'button', null, '+' );
			minus.type = plus.type = 'button';
			bar.appendChild( secLabel );
			bar.appendChild( minus );
			bar.appendChild( plus );
		}
		el.appendChild( bar );
		var parts = h( 'div', 'tc2sv-parts' );
		el.appendChild( parts );
		if ( def.research ) { el.appendChild( h( 'div', 'tc2sv-research', 'Needs the research ' + def.research + '.' ) ); }

		var cells = [], height = 0, meshes = [], group = null, building = 0;
		function chars() {
			var seen = [];
			def.layers.forEach( function ( l ) {
				l.rows.forEach( function ( r ) {
					r.split( '' ).forEach( function ( ch ) {
						if ( ch !== ' ' && seen.indexOf( ch ) < 0 && def.key[ ch ] && def.key[ ch ].blocks.length ) { seen.push( ch ); }
					} );
				} );
			} );
			return seen;
		}
		function shown( ch ) {
			var b = def.key[ ch ].blocks;
			return b[ Math.floor( Date.now() / CYCLE_MS ) % b.length ];
		}
		function times( l ) { return l.repeat ? Math.max( l.repeat[ 0 ], Math.min( l.repeat[ 1 ], state.repeats ) ) : 1; }
		function count( ch ) {
			var n = 0;
			def.layers.forEach( function ( l ) {
				var k = 0;
				l.rows.forEach( function ( r ) { k += r.split( ch ).length - 1; } );
				n += k * times( l );
			} );
			return n;
		}

		function rebuild() {
			var token = ++building;
			cells = [];
			var y = 0, sx = 0, sz = 0;
			def.layers.forEach( function ( l ) {
				for ( var k = 0; k < times( l ); k++, y++ ) {
					sz = Math.max( sz, l.rows.length );
					l.rows.forEach( function ( row, r ) {
						sx = Math.max( sx, row.length );
						row.split( '' ).forEach( function ( ch, c ) {
							if ( ch !== ' ' && def.key[ ch ] && def.key[ ch ].blocks.length ) {
								cells.push( { x: c, y: y, z: r, ch: ch, name: shown( ch ) } );
							}
						} );
					} );
				}
			} );
			height = y;
			if ( state.layer >= height ) { state.layer = -1; }
			var at = {};
			cells.forEach( function ( c ) { at[ c.x + ',' + c.y + ',' + c.z ] = c; } );
			var visible = cells.filter( function ( c ) { return state.layer < 0 || c.y === state.layer; } );
			Promise.all( visible.map( function ( c ) {
				var m = models[ c.name ];
				if ( !m ) { return Promise.resolve( null ); }
				return buildBlock( m, textures, [ c.x, c.y, c.z ], c.name, function ( dx, dy, dz ) {
					var n = at[ ( c.x + dx ) + ',' + ( c.y + dy ) + ',' + ( c.z + dz ) ];
					return n && ( state.layer < 0 || n.y === state.layer ) ? n.name : null;
				} ).then( function ( g ) {
					g.traverse( function ( o ) { o.userData.cell = c; } );
					return g;
				} );
			} ) ).then( function ( groups ) {
				if ( token !== building ) { return; }
				if ( group ) { stage.scene.remove( group ); }
				group = new THREE.Group();
				meshes = [];
				groups.forEach( function ( g ) {
					if ( g ) { group.add( g ); g.traverse( function ( o ) { if ( o.isMesh ) { meshes.push( o ); } } ); }
				} );
				stage.scene.add( group );
			} );
			var size = Math.max( sx, height, sz );
			stage.center.set( ( sx / 2 - 0.5 ) * 16, ( state.layer >= 0 ? state.layer : height / 2 - 0.5 ) * 16, ( sz / 2 - 0.5 ) * 16 );
			if ( !stage.sized ) { stage.distance = size * 16 * 2.4 + 20; stage.sized = true; }
			stage.minDistance = 16;
			stage.maxDistance = size * 16 * 8;
			layerBtn.textContent = 'Layer: ' + ( state.layer < 0 ? 'all' : ( state.layer + 1 ) + '/' + height );
			if ( secLabel ) {
				secLabel.textContent = 'Sections: ' + state.repeats;
				minus.disabled = state.repeats <= minRep;
				plus.disabled = state.repeats >= maxRep;
			}
			parts.textContent = '';
			chars().forEach( function ( ch ) {
				var key = def.key[ ch ], name = key.item || shown( ch ), p = h( 'span', 'tc2sv-part' );
				var url = opts.iconUrl && opts.iconUrl( key.items ? key.items[ key.blocks.indexOf( shown( ch ) ) ] || name : name );
				if ( url ) {
					var img = h( 'img' );
					img.src = url;
					img.alt = name;
					img.width = img.height = 24;
					p.appendChild( img );
				}
				p.appendChild( h( 'span', null, count( ch ) + ' × ' + ( key.items ? key.items[ key.blocks.indexOf( shown( ch ) ) ] || name : name ) ) );
				p.title = key.blocks.length > 1 ? 'Any of: ' + ( key.items || key.blocks ).join( ', ' ) : '';
				parts.appendChild( p );
			} );
		}

		layerBtn.addEventListener( 'click', function () { state.layer = state.layer + 1 >= height ? -1 : state.layer + 1; rebuild(); } );
		layerBtn.addEventListener( 'contextmenu', function ( e ) { e.preventDefault(); state.layer = state.layer < 0 ? height - 1 : state.layer - 1; rebuild(); } );
		if ( minus ) {
			minus.addEventListener( 'click', function () { state.repeats = Math.max( minRep, state.repeats - 1 ); state.layer = -1; rebuild(); } );
			plus.addEventListener( 'click', function () { state.repeats = Math.min( maxRep, state.repeats + 1 ); state.layer = -1; rebuild(); } );
		}

		var ray = new THREE.Raycaster();
		function hover() {
			if ( !stage.mouse || !meshes.length ) { tip.style.display = 'none'; return; }
			ray.setFromCamera( new THREE.Vector2( stage.mouse.x, stage.mouse.y ), stage.camera );
			var hit = ray.intersectObjects( meshes )[ 0 ];
			if ( !hit ) { tip.style.display = 'none'; return; }
			var c = hit.object.userData.cell, key = def.key[ c.ch ], names = key.items || key.blocks;
			var lines = [ key.items ? names[ key.blocks.indexOf( c.name ) ] : c.name ];
			if ( names.length > 1 ) {
				lines.push( 'Any of: ' + names.join( ', ' ) );
				if ( ( def.uniform || '' ).indexOf( c.ch ) >= 0 ) { lines.push( 'All of them the same kind' ); }
			}
			if ( key.note ) { lines.push( key.note ); }
			tip.textContent = lines.join( '\n' );
			tip.style.left = ( stage.mouse.px + 12 ) + 'px';
			tip.style.top = ( stage.mouse.py + 12 ) + 'px';
			tip.style.display = 'block';
		}

		rebuild();
		( function loop() {
			if ( !stage.alive() ) { return; }
			var cyc = Math.floor( Date.now() / CYCLE_MS );
			if ( cyc !== state.cycle ) {   // alternatives (several blocks for one key) take turns
				var multi = chars().some( function ( ch ) { return def.key[ ch ].blocks.length > 1; } );
				if ( multi && state.cycle >= 0 ) { rebuild(); }
				state.cycle = cyc;
			}
			stage.render();
			hover();
			requestAnimationFrame( loop );
		}() );
		return stage;
	}

	root.TC2Viewer = { block: block, structure: structure, buildBlock: buildBlock };
}( typeof window !== 'undefined' ? window : this ) );
