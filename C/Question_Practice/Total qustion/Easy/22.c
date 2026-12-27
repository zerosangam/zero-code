#include <stdio.h>
#include <math.h>
int main()
{
    int a;
    printf("Enter your number : ");
    scanf("%d", &a);

    float b = sqrt(a);
    printf("%f\n", b);

    return 0;
}