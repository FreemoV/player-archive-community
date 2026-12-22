// On Windows, os.tmpdir() can be set to a shared or redirected location.
// Create the staging directory with an explicit, protected DACL before putting
// any LevelDB bytes into it. No shell inputs are interpolated into this script.
import { execFile } from "node:child_process";
import { realpath } from "node:fs/promises";
import path from "node:path";
import { promisify } from "node:util";

const exec = promisify(execFile);
const prepare = String.raw`
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$sidType = [Security.Principal.SecurityIdentifier]
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
try {
    $user = $identity.User
    if ($null -eq $user) { throw 'No current Windows user.' }
    $trusted = @($user.Value, 'S-1-5-18', 'S-1-5-32-544')
    $known = [Environment]::GetFolderPath([Environment+SpecialFolder]::LocalApplicationData)
    if (-not $known -or $known -notmatch '^[A-Za-z]:[\\/]') { throw 'No local Windows profile path.' }
    $known = [IO.Path]::GetFullPath($known).TrimEnd([char]92)
    $base = if ($env:LOCALAPPDATA) {$env:LOCALAPPDATA} else {$known}
    if ($base -notmatch '^[A-Za-z]:[\\/]') { throw 'Temporary base is not local.' }
    $base = [IO.Path]::GetFullPath($base).TrimEnd([char]92)
    if (-not ($base.Equals($known, [StringComparison]::OrdinalIgnoreCase) -or
              $base.StartsWith($known + [char]92, [StringComparison]::OrdinalIgnoreCase))) {
        throw 'Temporary base is not inside the current user profile.'
    }
    $drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($base))
    if ($drive.DriveType -ne [IO.DriveType]::Fixed) { throw 'Temporary base is not on a fixed drive.' }
    $current = $base
    while ($current) {
        $attrs = [IO.File]::GetAttributes($current)
        if (($attrs -band [IO.FileAttributes]::Directory) -eq 0 -or
            ($attrs -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'Unexpected temporary path component.' }
        $parent = [IO.Directory]::GetParent($current)
        $current = if ($null -eq $parent) { $null } else { $parent.FullName }
    }
    $sections = [Security.AccessControl.AccessControlSections]::Access -bor [Security.AccessControl.AccessControlSections]::Owner
    $rights = [Security.AccessControl.FileSystemRights]
    $write = $rights::WriteData -bor $rights::AppendData -bor $rights::WriteAttributes -bor
        $rights::WriteExtendedAttributes -bor $rights::DeleteSubdirectoriesAndFiles -bor
        $rights::Delete -bor $rights::ChangePermissions -bor $rights::TakeOwnership -bor 0x40000000 -bor 0x10000000
    $current = $base
    while ($true) {
        $parentAcl = [IO.Directory]::GetAccessControl($current, $sections)
        if ($trusted -notcontains $parentAcl.GetOwner($sidType).Value) { throw 'Unexpected temporary base owner.' }
        foreach ($rule in $parentAcl.GetAccessRules($true, $true, $sidType)) {
            if ($rule.AccessControlType -eq [Security.AccessControl.AccessControlType]::Allow -and
                ($rule.PropagationFlags -band [Security.AccessControl.PropagationFlags]::InheritOnly) -eq 0 -and
                ($rule.FileSystemRights -band $write) -ne 0 -and $trusted -notcontains $rule.IdentityReference.Value) {
                throw 'Temporary base allows writes by other principals.'
            }
        }
        if ($current.Equals($known, [StringComparison]::OrdinalIgnoreCase)) { break }
        $current = [IO.Directory]::GetParent($current).FullName
    }

    $acl = [Security.AccessControl.DirectorySecurity]::new()
    $acl.SetOwner($user)
    $acl.SetAccessRuleProtection($true, $false)
    $inherit = [Security.AccessControl.InheritanceFlags]::ContainerInherit -bor [Security.AccessControl.InheritanceFlags]::ObjectInherit
    foreach ($id in $trusted) {
        $rule = [Security.AccessControl.FileSystemAccessRule]::new(
            [Security.Principal.SecurityIdentifier]::new($id),
            $rights::FullControl, $inherit, [Security.AccessControl.PropagationFlags]::None,
            [Security.AccessControl.AccessControlType]::Allow)
        $acl.AddAccessRule($rule)
    }
    $target = [IO.Path]::Combine($base, 'player-archive-hydra-' + [Guid]::NewGuid().ToString('N'))
    if ([IO.Directory]::Exists($target) -or [IO.File]::Exists($target)) { throw 'Temporary name collision.' }
    $created = [IO.Directory]::CreateDirectory($target, $acl)
    try {
        $actual = $created.GetAccessControl($sections)
        if (-not $actual.AreAccessRulesProtected -or $actual.GetOwner($sidType).Value -ne $user.Value) {
            throw 'Could not verify private staging owner.'
        }
        $seen = @()
        foreach ($rule in $actual.GetAccessRules($true, $true, $sidType)) {
            if ($trusted -notcontains $rule.IdentityReference.Value -or $rule.IsInherited -or
                $rule.AccessControlType -ne [Security.AccessControl.AccessControlType]::Allow -or
                ($rule.FileSystemRights -band $rights::FullControl) -ne $rights::FullControl) {
                throw 'Could not verify private staging permissions.'
            }
            $seen += $rule.IdentityReference.Value
        }
        foreach ($id in $trusted) {
            if ($seen -notcontains $id) { throw 'Missing private staging permissions.' }
        }
    } catch {
        # The new directory is still empty: never recurse during ACL setup.
        try { [IO.Directory]::Delete($created.FullName, $false) } catch {}
        throw
    }
    [Console]::WriteLine($base)
    [Console]::WriteLine($target)
} finally {
    $identity.Dispose()
}
`;

export async function createWindowsHydraStage() {
  const systemRoot = process.env.SystemRoot;
  try {
    if (!/^[A-Za-z]:[\\/]/.test(systemRoot ?? "")) throw new Error("Missing Windows root");
    const shell = path.join(systemRoot, "System32", "WindowsPowerShell", "v1.0", "powershell.exe");
    // Windows PowerShell's UTF-16LE argument format avoids shell-quoting issues.
    const encoded = Buffer.from(prepare, "utf16le").toString("base64");
    const { stdout } = await exec(shell, ["-NoLogo", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
      { windowsHide: true, timeout: 12_000, maxBuffer: 8_192 });
    const [base, target, unexpected] = stdout.trim().split(/\r?\n/);
    if (unexpected !== undefined) throw new Error("Unexpected Windows staging response");
    if (typeof base !== "string" || typeof target !== "string" || !path.isAbsolute(base) || !path.isAbsolute(target))
      throw new Error("Unexpected Windows staging response");
    const actualBase = await realpath(base);
    const actualTarget = await realpath(target);
    const relative = path.relative(actualBase, actualTarget);
    // Later recursive cleanup can only target the verified direct child.
    if (!/^player-archive-hydra-[a-f0-9]{32}$/.test(relative) || path.basename(target) !== relative)
      throw new Error("Unexpected Windows staging directory");
    return actualTarget;
  } catch {
    // Don't print raw filesystem paths, SIDs, ACLs or PowerShell diagnostics.
    throw new Error("HYDRA_PRIVATE_TEMP: could not create a verified private local Hydra snapshot directory.");
  }
}
