// A fresh, diskless ARM64 VM per stage. The only output device is a serial pipe.
import Foundation
import Virtualization

final class Delegate: NSObject, VZVirtualMachineDelegate {
    func guestDidStop(_ vm: VZVirtualMachine) { exit(0) }
    func virtualMachine(_ vm: VZVirtualMachine, didStopWithError error: Error) { exit(70) }
}

guard VZVirtualMachine.isSupported, CommandLine.arguments.count == 3 else { exit(64) }
let config = VZVirtualMachineConfiguration()
config.cpuCount = 1
config.memorySize = 1024 * 1024 * 1024
let loader = VZLinuxBootLoader(kernelURL: URL(fileURLWithPath: CommandLine.arguments[1]))
loader.initialRamdiskURL = URL(fileURLWithPath: CommandLine.arguments[2])
loader.commandLine = "console=hvc0 quiet loglevel=3 panic=-1 rdinit=/init random.trust_cpu=on"
config.bootLoader = loader
config.entropyDevices = [VZVirtioEntropyDeviceConfiguration()]
let port = VZVirtioConsoleDeviceSerialPortConfiguration()
port.attachment = VZFileHandleSerialPortAttachment(fileHandleForReading: nil, fileHandleForWriting: .standardOutput)
config.serialPorts = [port]
guard config.networkDevices.isEmpty, config.storageDevices.isEmpty,
      config.directorySharingDevices.isEmpty, config.socketDevices.isEmpty else { exit(65) }
do { try config.validate() } catch { exit(66) }
let vm = VZVirtualMachine(configuration: config)
let delegate = Delegate()
vm.delegate = delegate
vm.start { result in
    if case .failure = result { exit(67) }
}
dispatchMain()
