/* Read-only, whole-machine power telemetry on supported Mac notebooks.
 * Only public IORegistry access. No private applications or battery IDs.
 * The dictionary keys are device specific, not a published wattmeter ABI. */
#include <CoreFoundation/CoreFoundation.h>
#include <IOKit/IOKitLib.h>
#include <stdint.h>
#include <limits.h>
static int64_t values[6];
static int lookup(CFDictionaryRef d, CFStringRef name, int64_t *value) {
    CFTypeRef v = CFDictionaryGetValue(d, name);
    return v && CFGetTypeID(v) == CFNumberGetTypeID() &&
        CFNumberGetValue((CFNumberRef)v, kCFNumberSInt64Type, value);
}
int32_t fpp_v_refresh(void) {
    io_service_t service = IOServiceGetMatchingService(kIOMainPortDefault,
                                                     IOServiceMatching("AppleSmartBattery"));
    if (service == IO_OBJECT_NULL) return -1;
    CFTypeRef info=IORegistryEntryCreateCFProperty(service,CFSTR("PowerTelemetryData"),NULL,0);
    CFTypeRef ac=IORegistryEntryCreateCFProperty(service,CFSTR("ExternalConnected"),NULL,0);
    CFTypeRef charging=IORegistryEntryCreateCFProperty(service,CFSTR("IsCharging"),NULL,0);
    IOObjectRelease(service);
    int ok=0;
    if(info && CFGetTypeID(info)==CFDictionaryGetTypeID()){
        CFDictionaryRef data=(CFDictionaryRef)info;
        ok=lookup(data,CFSTR("SystemLoadAccumulatorCount"),values) &&
           lookup(data,CFSTR("AccumulatedSystemLoad"),values+1) &&
           lookup(data,CFSTR("SystemPowerInAccumulatorCount"),values+2) &&
           lookup(data,CFSTR("AccumulatedSystemPowerIn"),values+3) &&
           lookup(data,CFSTR("PowerTelemetryErrorCount"),values+4);
    }
    values[5]=(ac && charging && CFEqual(ac,kCFBooleanTrue) && CFEqual(charging,kCFBooleanFalse));
    if (info) CFRelease(info);
    if (ac) CFRelease(ac);
    if (charging) CFRelease(charging);
    return ok ? (int)values[5] : -1;
}
int64_t fpp_v_field(int32_t index) {
    return index>=0 && index<6 ? values[index] : -1;
}
