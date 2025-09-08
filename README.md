# Gradle Publishing from POM Dependencies

`libs/*.pom`ファイルから依存関係を自動的に抽出してGradleの`build.gradle`ファイルを生成するPythonスクリプト。

## 概要

手動でGradleのMaven Publication設定を管理する代わりに、既存のPOMファイルから依存関係情報を自動抽出し、適切なGradleスクリプトを生成します。

## ファイル構成

```bash
gradle-publish/
├── libs/                   # JARファイルとPOMファイル
│   ├── *.jar               # アーティファクトJARファイル
│   └── *.pom               # Maven POMファイル
├── generate_from_poms.py   # POMから依存関係を抽出するPythonスクリプト
└── README.md               # このファイル
```

## 使用方法

### TL;DR

```bash
# アプリのリポジトリにて、必要ライブラリー依存関係を解決してローカルキャッシュに取得
# これにより、NEXUSリポジトリからライブラリが`~/.gradle/caches/modules-2/files-2.1/`に保存される
./gradlew clean build

# 必要分必要ライブラリファイル（JARとPOM）をGradleキャッシュから`libs/`ディレクトリにコピー
# すでに格納済みの分は重複publishできないため、エラーになる

# 本リポジトリにて、Gradleファイルを自動生成
python3 generate_from_poms.py > build.gradle

# 生成したbuild.gradleを開き、repositories{}でURLを適宜編集
vim build.gradle

# GCP認証
gcloud auth login
gcloud auth application-default
# Google Cloud Platform認証トークンの設定
export GOOGLE_OAUTH_ACCESS_TOKEN=$(gcloud auth application-default print-access-token)

# publishing
./gradlew publish
```

### 初期セットアップ（ライブラリファイルの準備）

#### Gradleキャッシュからのコピー

ライブラリファイル（JARとPOM）をGradleキャッシュから`libs/`ディレクトリにコピー：

まずNEXUSリポジトリ向きの状態で、必要ライブラリーをローカル環境にダウンロードする。

アプリケーションのコードにて、NEXUSリポジトリが`build.gradle`または`settings.gradle`で設定されていることを確認してください：

```gradle
// build.gradle または settings.gradle
repositories {
    maven {
      url "$nexusHost/$nexusRepositoryPath/$nexusMvnPublic"
      credentials {
        username nexusUsername
        password nexusPassword
      }
    }
}
```

```bash
# 依存関係を解決してローカルキャッシュに取得
./gradlew clean build

# または依存関係の解決のみ実行
./gradlew resolveDependencies

```

これにより、NEXUSリポジトリからライブラリが`~/.gradle/caches/modules-2/files-2.1/`に保存されます。

```bash
# libsディレクトリの作成
mkdir -p libs
```

#### ファイルの確認

```bash
# コピーされたファイルの確認
ls -la libs/

# JARとPOMのペアが揃っているかチェック
ls libs/*.jar | sed 's/\.jar$//' | while read base; do
  if [ ! -f "${base}.pom" ]; then
    echo "Missing POM for: ${base}.jar"
  fi
done
```

### 基本的な使用方法

```bash
# Gradleファイルを自動生成
python3 generate_from_poms.py > build.gradle

# 構文チェック
gradle tasks --dry-run

# 既存ファイルとの比較（必要に応じて）
diff build-manual.gradle build.gradle

# 生成したbuild.gradleを開き、repositories{}でURLを適宜編集
```

### 特定のライブラリの確認

```bash
# 特定のライブラリの設定を確認
python3 generate_from_poms.py | grep -A 15 "asciidoc("
```

## スクリプトの機能

### 処理内容

1. `libs/`ディレクトリ内の全ての`.pom`ファイルをアルファベット順でスキャン
2. 対応する`.jar`ファイルの存在を確認
3. POMファイルからgroupId, artifactId, version, dependencies, exclusionsを抽出
4. camelCase形式でpublication名を生成
5. Gradle Publication形式に変換して出力

### 主な特徴

- **完全自動**: POMファイルから全ての情報を自動抽出
- **Exclusions対応**: `<exclusions>`も正しく処理
- **エラーハンドリング**: JARファイル不足やXML解析エラーを適切に処理
- **シンプル**: 余計なコメントや複雑なロジックを排除

## 生成される設定例

```gradle
plugins {
    id 'maven-publish'
}

publishing {
    publications {
        asciidoc(MavenPublication) {
            artifact file('libs/asciidoc-2.0.2.jar')
            groupId = 'com.test.gradle'
            artifactId = 'asciidoc'
            version = '2.0.2'
            pom {
                withXml {
                    def dependenciesNode = asNode().appendNode('dependencies')
                    dependenciesNode.appendNode('dependency').with {
                        appendNode('groupId', 'commons-io')
                        appendNode('artifactId', 'commons-io')
                        appendNode('version', '2.16.1')
                        appendNode('scope', 'runtime')
                    }
                    dependenciesNode.appendNode('dependency').with {
                        appendNode('groupId', 'org.apache.pdfbox')
                        appendNode('artifactId', 'pdfbox')
                        appendNode('version', '2.0.31')
                        appendNode('scope', 'runtime')
                    }
                }
            }
        }
        openapiGenerator(MavenPublication) {
            artifact file('libs/openapi-generator-4.1.2.jar')
            groupId = 'com.test.gradle'
            artifactId = 'openapi-generator'
            version = '4.1.2'
            pom {
                withXml {
                    def dependenciesNode = asNode().appendNode('dependencies')
                    dependenciesNode.appendNode('dependency').with {
                        appendNode('groupId', 'org.openapitools')
                        appendNode('artifactId', 'openapi-generator-gradle-plugin')
                        appendNode('version', '7.8.0')
                        appendNode('scope', 'runtime')
                        def exclusionsNode = appendNode('exclusions')
                        def exclusionNode = exclusionsNode.appendNode('exclusion')
                        exclusionNode.appendNode('groupId', 'org.slf4j')
                        exclusionNode.appendNode('artifactId', 'slf4j-simple')
                    }
                }
            }
        }
    }
}
```

## トラブルシューティング

### よくある問題

1. **JARファイルが見つからない**
   ```
   // Warning: JAR file not found for library-name
   ```
   → `libs/`ディレクトリに対応する`.jar`ファイルがあることを確認

2. **XML解析エラー**
   ```
   // Error processing library-name.pom: XML parsing error
   ```
   → POMファイルの形式を確認

3. **リポジトリが違う**

   → repositories{}のURLをよく確認してください

4. **Received status code 401 from server: Unauthorized**

   → 権限エラーのため、export GOOGLE_OAUTH_ACCESS_TOKEN=$(gcloud auth application-default print-access-token)を忘れずに

5. **GitHub Packages特有の問題**

   → Personal Access Token (PAT) が `write:packages` 権限を持っていることを確認

   → リポジトリのオーナー/組織名とパッケージ名が一致していることを確認

### デバッグ方法

```bash
# 詳細なエラー情報を確認
python3 -u generate_from_poms.py 2>&1 | tee generation.log
```

## 更新手順

1. `libs/`ディレクトリに新しいJAR/POMペアを追加
2. スクリプトを再実行: `python3 generate_from_poms.py > build.gradle`
3. 生成されたファイルを確認・テスト
4. 必要に応じてbuild.gradleを置き換え

## パブリッシュ手順

生成されたGradleファイルを使用して実際にライブラリをリポジトリにパブリッシュする手順：

**注意**: `--refresh-dependencies`オプションを使用することで、キャッシュされた依存関係を強制的に更新し、最新の状態でパブリッシュできます。特に依存関係が変更された場合に推奨されます。

### 環境変数の設定

#### Google Artifact Registry の場合

```bash
gcloud auth login
gcloud auth application-default

# Google Cloud Platform認証トークンの設定
export GOOGLE_OAUTH_ACCESS_TOKEN=$(gcloud auth application-default print-access-token)
```

#### GitHub Packages の場合

```bash
# GitHub認証情報の設定
export USERNAME=your-github-username
export TOKEN=your-github-personal-access-token

# または gradle.properties で設定
# gpr.user=your-github-username
# gpr.key=your-github-personal-access-token
```

### パブリッシュの実行

```bash
# 自動生成されたGradleファイルを使用してパブリッシュ
./gradlew publish

# または元のbuild-manual.gradleファイルを使用
./gradlew -b build-manual.gradle publish

# 元ファイルでも依存関係を更新してパブリッシュ
./gradlew -b build-manual.gradle publish --refresh-dependencies
```

### 特定のライブラリのみパブリッシュ

```bash
# 特定のpublicationのみパブリッシュ
./gradlew publishAsciidocPublicationToArtifactRegistryRepository

# 依存関係を更新して特定のpublicationをパブリッシュ
./gradlew publishAsciidocPublicationToArtifactRegistryRepository --refresh-dependencies

# 複数のpublicationを指定
./gradlew publishAsciidocPublicationToArtifactRegistryRepository publishRedpenPublicationToArtifactRegistryRepository --refresh-dependencies
```

### パブリッシュ状況の確認

```bash
# 利用可能なパブリッシュタスクを確認
./gradlew tasks --group=publishing

# パブリッシュのDry Run（実際にはパブリッシュしない）
./gradlew publish --dry-run

# 依存関係を更新してDry Run
./gradlew publish --dry-run --refresh-dependencies
```
