<?php
# Versioned settings, included at the end of the generated (secret-bearing)
# /srv/e0-wiki/LocalSettings.php.

$wgSitename = "Enigmatica Zero Wiki";
$wgMetaNamespace = "E0Wiki";
$wgServer = "https://e0.wiki.varnaparna.fun";
$wgScriptPath = "";
$wgArticlePath = "/wiki/$1";
$wgUsePathInfo = true;

# Editing: page content is owned by the git repo (enigmatica0/e0-wiki); wiki edits
# by registered users are exported back to it by tools/sync.py.
$wgGroupPermissions['*']['createaccount'] = false;
$wgGroupPermissions['*']['edit'] = false;
$wgGroupPermissions['user']['edit'] = true;

$wgEnableUploads = true;
$wgMaxUploadSize = 32 * 1024 * 1024;
$wgFileExtensions = array_merge( $wgFileExtensions, [ 'gif', 'png', 'webp', 'svg' ] );
$wgNamespacesWithSubpages[NS_MAIN] = true;

if ( function_exists( 'apcu_fetch' ) ) {
	$wgMainCacheType = CACHE_ACCEL;
}
$wgParserCacheType = CACHE_DB;
$wgCacheDirectory = "/var/www/data/cache";

wfLoadExtension( 'ParserFunctions' );
$wgPFEnableStringFunctions = true;
wfLoadExtension( 'Scribunto' );
$wgScribuntoDefaultEngine = 'luastandalone';
$wgScribuntoEngineConf['luastandalone']['luaPath'] = '/usr/bin/lua5.1';
wfLoadExtension( 'TemplateStyles' );
wfLoadExtension( 'SyntaxHighlight_GeSHi' ); # bundled pygmentize runs via `env python3`
wfLoadExtension( 'Cite' );
wfLoadExtension( 'CategoryTree' );
wfLoadExtension( 'WikiEditor' );
wfLoadExtension( 'CodeEditor' );
wfLoadExtension( 'TemplateData' );

# [[mcw:Iron Ingot]] links to the Minecraft Wiki (vanilla items and mobs).
$wgHooks['InterwikiLoadPrefix'][] = static function ( $prefix, &$iwData ) {
	if ( $prefix !== 'mcw' ) {
		return true;
	}
	$iwData = [ 'iw_prefix' => 'mcw', 'iw_url' => 'https://minecraft.wiki/w/$1', 'iw_api' => '',
		'iw_wikiid' => '', 'iw_local' => 0, 'iw_trans' => 0 ];
	return false;
};

# Bump to invalidate all cached page renders after a settings change.
$wgCacheEpoch = '20261205221940';
