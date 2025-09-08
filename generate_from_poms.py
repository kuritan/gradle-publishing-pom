#!/usr/bin/env python3

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

def parse_pom_file(pom_path):
    """Parse POM file and extract dependency information"""
    tree = ET.parse(pom_path)
    root = tree.getroot()
    
    # Handle namespace
    ns = {'maven': 'http://maven.apache.org/POM/4.0.0'}
    if root.tag.startswith('{'):
        ns_uri = root.tag.split('}')[0][1:]
        ns = {'maven': ns_uri}
    
    def get_text(element, path):
        elem = element.find(path, ns)
        return elem.text if elem is not None else ''
    
    # Extract basic information
    group_id = get_text(root, 'maven:groupId')
    artifact_id = get_text(root, 'maven:artifactId')
    version = get_text(root, 'maven:version')
    
    # Extract dependencies
    dependencies = []
    deps_element = root.find('maven:dependencies', ns)
    if deps_element is not None:
        for dep in deps_element.findall('maven:dependency', ns):
            # Extract exclusions if any
            exclusions = []
            exclusions_element = dep.find('maven:exclusions', ns)
            if exclusions_element is not None:
                for exclusion in exclusions_element.findall('maven:exclusion', ns):
                    exclusion_info = {
                        'groupId': get_text(exclusion, 'maven:groupId'),
                        'artifactId': get_text(exclusion, 'maven:artifactId')
                    }
                    exclusions.append(exclusion_info)
            
            dep_info = {
                'groupId': get_text(dep, 'maven:groupId'),
                'artifactId': get_text(dep, 'maven:artifactId'),
                'version': get_text(dep, 'maven:version'),
                'scope': get_text(dep, 'maven:scope') or 'runtime',
                'exclusions': exclusions
            }
            dependencies.append(dep_info)
    
    return {
        'groupId': group_id,
        'artifactId': artifact_id,
        'version': version,
        'dependencies': dependencies
    }

def escape_gradle_string(text):
    """Escape single quotes for Gradle strings"""
    return text.replace("'", "\\'") if text else text

def generate_publication(pom_info, jar_filename, publication_name=None):
    """Generate Gradle publication configuration"""
    if publication_name is None:
        artifact_id = pom_info['artifactId']
        # Simple camelCase conversion: remove hyphens and capitalize following words
        words = artifact_id.replace('-', ' ').split()
        publication_name = words[0] if words else artifact_id
        for word in words[1:]:
            publication_name += word.capitalize()
    
    lines = [
        f"        {publication_name}(MavenPublication) {{",
        f"            artifact file('libs/{escape_gradle_string(jar_filename)}')",
        f"            groupId = '{escape_gradle_string(pom_info['groupId'])}'",
        f"            artifactId = '{escape_gradle_string(pom_info['artifactId'])}'",
        f"            version = '{escape_gradle_string(pom_info['version'])}'"
    ]
    
    if pom_info['dependencies']:
        lines.extend([
            "            pom {",
            "                withXml {",
            "                    def dependenciesNode = asNode().appendNode('dependencies')"
        ])
        
        for dep in pom_info['dependencies']:
            lines.extend([
                "                    dependenciesNode.appendNode('dependency').with {",
                f"                        appendNode('groupId', '{escape_gradle_string(dep['groupId'])}')",
                f"                        appendNode('artifactId', '{escape_gradle_string(dep['artifactId'])}')",
                f"                        appendNode('version', '{escape_gradle_string(dep['version'])}')",
                f"                        appendNode('scope', '{escape_gradle_string(dep['scope'])}')"
            ])
            
            # Add exclusions if any
            if dep.get('exclusions'):
                lines.extend([
                    "                        def exclusionsNode = appendNode('exclusions')"
                ])
                for exclusion in dep['exclusions']:
                    lines.extend([
                        "                        def exclusionNode = exclusionsNode.appendNode('exclusion')",
                        f"                        exclusionNode.appendNode('groupId', '{escape_gradle_string(exclusion['groupId'])}')",
                        f"                        exclusionNode.appendNode('artifactId', '{escape_gradle_string(exclusion['artifactId'])}')"
                    ])
            
            lines.append("                    }")
        
        lines.extend([
            "                }",
            "            }"
        ])
    
    lines.append("        }")
    return '\n'.join(lines)

def main():
    libs_dir = Path('libs')
    
    # Check if libs directory exists
    if not libs_dir.exists():
        print(f"Error: '{libs_dir}' directory not found. Please create it and add JAR/POM files.")
        return 1
    
    pom_files = list(libs_dir.glob('*.pom'))
    
    if not pom_files:
        print(f"Warning: No POM files found in '{libs_dir}' directory.")
        return 1
    
    print("plugins {")
    print("    id 'maven-publish'")
    print("}")
    print()
    print("publishing {")
    print("    publications {")
    
    # Track publication names to detect duplicates
    publication_names = set()
    
    # Process POM files directly in alphabetical order
    for pom_file in sorted(pom_files):
        jar_file = pom_file.with_suffix('.jar')
        if not jar_file.exists():
            print(f"        // Warning: JAR file not found for {pom_file.stem}")
            continue
        
        try:
            pom_info = parse_pom_file(pom_file)
            
            # Generate publication name from artifact ID
            # Convert to camelCase
            # Examples:
            #   "code-checker" -> "CodeChecker"
            #   "profile-loader" -> "profileLoader"
            #   "multi-file-openapi" -> "multiFileOpenapi"
            artifact_id = pom_info['artifactId']
            words = artifact_id.replace('-', ' ').split()
            publication_name = words[0] if words else artifact_id
            for word in words[1:]:
                publication_name += word.capitalize()
            
            if publication_name in publication_names:
                print(f"        // Warning: Duplicate publication name '{publication_name}' for {pom_file.name}")
                publication_name = f"{publication_name}_{pom_info['version'].replace('.', '_')}"
                print(f"        // Using modified name: '{publication_name}'")
            
            publication_names.add(publication_name)
            publication = generate_publication(pom_info, jar_file.name, publication_name)
            print(publication)
        except ET.ParseError as e:
            print(f"        // XML Parse Error in {pom_file.name}: {e}")
        except Exception as e:
            print(f"        // Error processing {pom_file.name}: {e}")
    
    print("    }")
    print()
    print("    repositories {")
    print("        maven {")
    print("            // IMPORTANT: Update this URL to match your target repository")
    print("            ")
    print("            // Example for Google Artifact Registry:")
    print("            name = \"artifactRegistry\"")
    print("            url = \"https://asia-maven.pkg.dev/YOUR-PROJECT-ID/YOUR-REPOSITORY-NAME\"")
    print("            credentials {")
    print("                username = \"oauth2accesstoken\"")
    print("                password = System.getenv(\"GOOGLE_OAUTH_ACCESS_TOKEN\")")
    print("            }")
    print("            ")
    print("            // Alternative: GitHub Packages")
    print("            // name = \"GitHubPackages\"")
    print("            // url = \"https://maven.pkg.github.com/YOUR-USERNAME/YOUR-REPOSITORY\"")
    print("            // credentials {")
    print("            //     username = project.findProperty(\"gpr.user\") ?: System.getenv(\"USERNAME\")")
    print("            //     password = project.findProperty(\"gpr.key\") ?: System.getenv(\"TOKEN\")")
    print("            // }")
    print("        }")
    print("    }")
    print("}")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())