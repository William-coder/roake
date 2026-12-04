import argparse
import glob
import os
import re
import subprocess

import tomlkit

MAIN_VERSION_FILE = 'pixi.toml'
UPDATE_VERSION_FILES = ['pixi.toml', 'src/**/*/package.xml']

PROJECT_ROOT = os.getcwd()
GITIGNORE_FILE = os.path.join(PROJECT_ROOT, '.gitignore')


def abs_path(relative_path):
  return os.path.join(PROJECT_ROOT, relative_path)


def get_current_version():
  data = tomlkit.load(open(abs_path(MAIN_VERSION_FILE), 'rb'))
  return data.get('workspace', {}).get('version')


def bump_version(current_version, part):
  major, minor, patch = map(int, current_version.split('.'))

  if part == 'major':
    major += 1
    minor = 0
    patch = 0
  elif part == 'minor':
    minor += 1
    patch = 0
  elif part == 'patch':
    patch += 1
  else:
    raise ValueError(
      f"Invalid version part: {part}. Must be 'major', 'minor', or 'patch'"
    )

  return f'{major}.{minor}.{patch}'


def update_version(file_path, new_version):
  if file_path.endswith('.toml'):
    data = tomlkit.load(open(file_path, 'rb'))
    workspace = data.setdefault('workspace', {})
    workspace['version'] = new_version
    with open(file_path, 'w') as f:
      tomlkit.dump(data, f)
  elif file_path.endswith('.xml'):
    with open(file_path, 'r') as f:
      content = f.read()
    new_content = re.sub(
      r'<version>.*?</version>', f'<version>{new_version}</version>', content
    )
    with open(file_path, 'w') as f:
      f.write(new_content)


def update_version_files(new_version) -> list[str]:
  all_paths: list[str] = []
  for pattern in UPDATE_VERSION_FILES:
    matched_files = glob.glob(pattern)
    all_paths.extend(map(abs_path, matched_files))
  for file_path in all_paths:
    print(f'Updating version in {file_path} to {new_version}...')
    update_version(file_path, new_version)
  return all_paths


def run_git_commands(new_version, file_paths: list[str]):
  tag_name = f'v{new_version}'

  # 0. fmt
  subprocess.run(['dprint', 'fmt', *file_paths], check=True)

  # 1. git add
  print(f'Executing git add {file_paths}...')
  subprocess.run(['git', 'add', *file_paths], check=True)

  # 2. git commit
  commit_message = f'chore(release): bump version to v{new_version}'
  print(f"Executing git commit -m '{commit_message}'...")
  subprocess.run(['git', 'commit', '-m', commit_message], check=True)

  # 3. git tag
  print(f'Executing git tag {tag_name}...')
  subprocess.run(['git', 'tag', tag_name], check=True)

  print('\n✅ Successfully bumped version and created Git tag!')
  print(f'New version: {new_version}')
  print(f'Git Tag: {tag_name}')

  # 4. git push
  print(f'Executing git push {tag_name}...')
  subprocess.run(['git', 'push', '--follow-tags'], check=True)


def main():
  parser = argparse.ArgumentParser(
    description='Automatically bump the project version and create a Git tag.',
    epilog='Usage example: python version_bumper.py patch',
  )
  parser.add_argument(
    'part',
    choices=['major', 'minor', 'patch'],
    help='The part of the version to bump: major (X.0.0), minor (x.Y.0), or patch (x.y.Z)',  # noqa: E501
  )
  args = parser.parse_args()

  if not os.path.isdir('.git'):
    print('Error: this script must be run inside a Git repository.')
    exit(1)

  try:
    current_version = get_current_version()
    print(f'current version: {current_version}')

    new_version = bump_version(current_version, args.part)

    if new_version == current_version:
      print('Error: New version is the same as the current version.')
      exit(1)

    all_paths = update_version_files(new_version)
    run_git_commands(new_version, all_paths)

  except subprocess.CalledProcessError as e:
    print(f'\n Git command failed: {e}')
    print(
      '\nPlease ensure you have the necessary permissions and that Git is properly configured.'  # noqa: E501
    )
    exit(1)
  except Exception as e:
    print(f'\n Error: {e}')
    exit(1)


if __name__ == '__main__':
  main()
