#!/bin/sh
# Publish one build as a GitHub release.
#
# usage: create_release.sh DIR   (such as builds/release-v1.0-freebsd-15.2p1)
set -eu
dir=$1
tag=$(basename "$dir")
tag=${tag#release-}
version=${tag%%-freebsd-*}
kernel=${tag#*-freebsd-}

cat > notes.md <<EOF
Built and tested on this kernel. Load it only if \`uname -v\` prints exactly:

\`\`\`
$(cat "$dir/kernel-version.txt")
\`\`\`

Kernel package: \`FreeBSD-kernel-generic-$kernel\` (amd64, GENERIC)
EOF

gh release create "$tag" \
	--target "$GITHUB_SHA" \
	--title "gif_rss $version for FreeBSD $kernel" \
	--notes-file notes.md \
	"$dir/gif_rss.ko" "$dir/kernel-version.txt" "$dir/SHA256SUMS"
