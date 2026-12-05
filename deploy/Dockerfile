# MediaWiki LTS + interpreters needed by bundled extensions:
# python3 for SyntaxHighlight (bundled pygmentize), lua for Scribunto (system binary is
# more reliable than the bundled one on slim images).
FROM mediawiki:lts
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 lua5.1 \
 && rm -rf /var/lib/apt/lists/*
# TemplateStyles is not bundled with the tarball; its css-sanitizer dependency is in core vendor/.
RUN git clone -q --depth 1 -b REL1_43 https://gerrit.wikimedia.org/r/mediawiki/extensions/TemplateStyles extensions/TemplateStyles \
 && rm -rf extensions/TemplateStyles/.git
COPY short-urls.conf /etc/apache2/conf-enabled/short-urls.conf
# PHP's default 2M upload limit; nginx allows 32m.
COPY uploads.ini /usr/local/etc/php/conf.d/uploads.ini
