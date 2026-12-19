// Only the public Core ML completion block and device classes cross this boundary.
// Preference describes a compiled plan. Hardware execution needs a separate trace.
#import <CoreML/CoreML.h>
#import <Foundation/Foundation.h>

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        if (argc != 2 && argc != 3) return 2;
        NSURL *url = [NSURL fileURLWithFileSystemRepresentation:argv[1] isDirectory:YES relativeToURL:nil];
        MLModelConfiguration *config = [MLModelConfiguration new];
        config.computeUnits = MLComputeUnitsCPUAndNeuralEngine;
        dispatch_semaphore_t done = dispatch_semaphore_create(0);
        __block MLComputePlan *plan;
        [MLComputePlan loadContentsOfURL:url configuration:config completionHandler:^(MLComputePlan *p, NSError *err) {
            if (err) fprintf(stderr, "%s\n", err.localizedDescription.UTF8String);
            plan = p;
            dispatch_semaphore_signal(done);
        }];
        if (dispatch_semaphore_wait(done, dispatch_time(DISPATCH_TIME_NOW, 120 * NSEC_PER_SEC))) return 1;
        MLModelStructureProgramBlock *block = plan.modelStructure.program.functions[@"main"].block;
        if (!block) return 1;
        BOOL preferred = NO;
        unsigned projections = 0;
        for (MLModelStructureProgramOperation *op in block.operations) {
            NSString *name = op.operatorName;
            if ([name isEqualToString:@"const"]) continue;
            id device = [plan computeDeviceUsageForMLProgramOperation:op].preferredComputeDevice;
            printf("operation: %s preferred: %s\n", name.UTF8String,
                   device ? NSStringFromClass([device class]).UTF8String : "unknown");
            if ([[name componentsSeparatedByString:@"."].lastObject isEqualToString:@"conv"]) {
                ++projections;
                preferred = [device isKindOfClass:[MLNeuralEngineComputeDevice class]];
            }
        }
        if (projections != 1) return 1;
        if (argc == 3) {
            FILE *out = fopen(argv[2], "wx");
            if (!out) return 1;
            int rc = fputc(preferred ? '1' : '0', out);
            if (fclose(out) || rc == EOF) return 1;
        }
        return 0;
    }
}
