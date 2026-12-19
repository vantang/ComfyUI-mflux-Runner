#import <Foundation/Foundation.h>
#include <libproc.h>
#include <mach/mach.h>
#include <sys/sysctl.h>

int main(int argc, char **argv) {
    @autoreleasepool {
        NSNotificationCenter *center = [NSNotificationCenter defaultCenter];
        id observer = [center addObserverForName:NSProcessInfoThermalStateDidChangeNotification
                                          object:nil queue:nil usingBlock:^(NSNotification *note) {}];
        long thermal = (long)[NSProcessInfo processInfo].thermalState;
        [center removeObserver:observer];
        int pressure = 0;
        size_t size = sizeof pressure;
        if (sysctlbyname("kern.memorystatus_vm_pressure_level", &pressure, &size, NULL, 0)) return 1;
        vm_statistics64_data_t vm;
        mach_msg_type_number_t count = HOST_VM_INFO64_COUNT;
        if (host_statistics64(mach_host_self(), HOST_VM_INFO64, (host_info64_t)&vm, &count)) return 2;
        struct rusage_info_v2 usage = {0};
        if (argc > 1) proc_pid_rusage(atoi(argv[1]), RUSAGE_INFO_V2, (rusage_info_t *)&usage);
        printf("%ld %d %llu %llu\n", thermal,
               pressure, vm.swapouts * vm_kernel_page_size, usage.ri_phys_footprint);
    }
}
