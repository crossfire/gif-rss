#!/bin/sh
# Publish one build as a GitHub release.
#
# usage: create_release.sh DIR   (named after the tag, such as builds/v1.0-freebsd-15.2p1)
set -eu
cd "$1"
tag=$(basename "$1")
version=${tag%%-freebsd-*}
kernel=${tag#*-freebsd-}

cat > notes.md <<EOF
Built and tested on this kernel. Load it only if \`uname -v\` prints exactly:

\`\`\`
$(cat kernel-version.txt)
\`\`\`

Kernel package: \`FreeBSD-kernel-generic-$kernel\` (amd64, GENERIC)
EOF

gh release create "$tag" \
	--target "$GITHUB_SHA" \
	--title "gif_rss $version for FreeBSD $kernel" \
	--notes-file notes.md \
	gif_rss.ko kernel-version.txt SHA256SUMS
