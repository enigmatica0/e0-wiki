# MediaWiki LTS + interpreters needed by bundled extensions:
# python3 for SyntaxHighlight (bundled pygmentize), lua for Scribunto (system binary is
# more reliable than the bundled one on slim images).
FROM mediawiki:lts
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 lua5.1 \
 && rm -rf /var/lib/apt/lists/*
COPY short-urls.conf /etc/apache2/conf-enabled/short-urls.conf
