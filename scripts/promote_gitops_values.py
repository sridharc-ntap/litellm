import sys
import re

def update_image_tag(file_path, new_tag):
    with open(file_path, 'r') as f:
        content = f.read()

    # Pattern matching image tag: tag: "v1.112.0" or tag: v1.112.0
    pattern = r'(tag:\s*["\']?)[vV]?[0-9]+\.[0-9]+\.[0-9]+([\-][0-9A-Za-z.-]+)?(["\']?)'
    new_content, count = re.subn(pattern, r'\g<1>' + new_tag + r'\g<3>', content)

    if count == 0:
        # Fallback regex for generic tag field under image block
        pattern_fallback = r'(image:\s*\n\s*repository:.*\n\s*tag:\s*["\']?).*?(["\']?)'
        new_content, count = re.subn(pattern_fallback, r'\g<1>' + new_tag + r'\g<2>', content)

    if count == 0:
        print(f"Error: Could not find image tag pattern in {file_path}", file=sys.stderr)
        sys.exit(1)

    with open(file_path, 'w') as f:
        f.write(new_content)
    print(f"Successfully updated image tag in {file_path} to {new_tag}")

def update_production_revision(file_path, new_revision):
    with open(file_path, 'r') as f:
        content = f.read()

    # Pattern matching targetRevision in Argo CD application manifest
    pattern = r'(targetRevision:\s*["\']?).*?(["\']?)'
    new_content, count = re.subn(pattern, r'\g<1>' + new_revision + r'\g<2>', content)

    if count == 0:
        print(f"Error: Could not find targetRevision pattern in {file_path}", file=sys.stderr)
        sys.exit(1)

    with open(file_path, 'w') as f:
        f.write(new_content)
    print(f"Successfully updated targetRevision in {file_path} to {new_revision}")

if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Usage: python3 promote_gitops_values.py [image|production-revision] <file_path> <new_value>", file=sys.stderr)
        sys.exit(1)

    op = sys.argv[1]
    file_path = sys.argv[2]
    new_val = sys.argv[3]

    if op == "image":
        update_image_tag(file_path, new_val)
    elif op == "production-revision":
        update_production_revision(file_path, new_val)
    else:
        print(f"Unknown operation: {op}", file=sys.stderr)
        sys.exit(1)
