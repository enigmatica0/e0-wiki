<?php
# Versioned settings, included at the end of the generated (secret-bearing)
# /srv/tc2-wiki/LocalSettings.php.

$wgSitename = "Thaumcraft 2 Wiki";
$wgMetaNamespace = "TC2Wiki";
$wgServer = "https://tc2.wiki.varnaparna.fun";
$wgScriptPath = "";
$wgArticlePath = "/wiki/$1";
$wgUsePathInfo = true;

# Editing: page content is owned by the git repo (enigmatica0/tc2-wiki); wiki edits
# by registered users are exported back to it by tools/sync.py.
$wgGroupPermissions['*']['createaccount'] = false;
$wgGroupPermissions['*']['edit'] = false;
$wgGroupPermissions['user']['edit'] = true;

$wgEnableUploads = true;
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
$wgCacheEpoch = '20261130115149';
